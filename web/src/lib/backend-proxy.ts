import { NextResponse } from "next/server";

const MAX_BODY_BYTES = 256 * 1024;
// Loopback for local runs; "backend" is the internal Compose service name (not published).
const BACKEND_HOSTS = ["127.0.0.1", "localhost", "[::1]", "backend"];
// Live mode may run extraction and the optional V0 comparison; the backend enforces its own provider timeout.
const BACKEND_TIMEOUT_MS = 120_000;
const baseUrl = () => {
  const value = (
    process.env.BACKEND_BASE_URL || "http://127.0.0.1:8000"
  ).replace(/\/$/, "");
  const url = new URL(value);
  if (
    url.protocol !== "http:" ||
    !BACKEND_HOSTS.includes(url.hostname) ||
    url.username ||
    url.password
  ) {
    throw new Error("Only a local or Compose-internal backend URL is supported.");
  }
  return value;
};

export function errorResponse(code: string, message: string, status: number) {
  return NextResponse.json(
    { code, message, retryable: status >= 500, trace_id: null },
    {
      status,
      headers: {
        "cache-control": "no-store",
        "x-content-type-options": "nosniff",
      },
    },
  );
}

export async function proxyBackend(path: string, init?: RequestInit) {
  try {
    const response = await fetch(`${baseUrl()}${path}`, {
      ...init,
      cache: "no-store",
      signal: AbortSignal.timeout(BACKEND_TIMEOUT_MS),
      headers: {
        ...(init?.body ? { "content-type": "application/json" } : {}),
        ...init?.headers,
      },
    });
    const body = await response.text();
    return new NextResponse(body, {
      status: response.status,
      headers: {
        "content-type":
          response.headers.get("content-type") || "application/json",
        "cache-control": "no-store",
        "x-content-type-options": "nosniff",
      },
    });
  } catch (error) {
    const timedOut =
      error instanceof DOMException && error.name === "TimeoutError";
    return errorResponse(
      timedOut ? "timeout" : "backend_unavailable",
      timedOut
        ? "The comparison took too long. You can retry or return to your documents."
        : "The local comparison service is not available. Check that it is running, then retry.",
      timedOut ? 504 : 503,
    );
  }
}

export async function proxyPost(request: Request, path: string) {
  const contentType = request.headers.get("content-type") || "";
  if (contentType.split(";")[0].trim().toLowerCase() !== "application/json") {
    return errorResponse(
      "unsupported_media_type",
      "Only JSON requests are accepted.",
      415,
    );
  }
  const requestUrl = new URL(request.url);
  const host = request.headers.get("host") || requestUrl.host;
  let localHost: URL;
  try {
    localHost = new URL(`${requestUrl.protocol}//${host}`);
  } catch {
    return errorResponse(
      "origin_not_allowed",
      "This request host is not allowed.",
      403,
    );
  }
  if (
    requestUrl.protocol !== "http:" ||
    !["127.0.0.1", "localhost", "[::1]"].includes(localHost.hostname)
  ) {
    return errorResponse(
      "origin_not_allowed",
      "This request host is not allowed.",
      403,
    );
  }
  const origin = request.headers.get("origin");
  if (origin) {
    try {
      const parsedOrigin = new URL(origin);
      if (
        parsedOrigin.protocol !== requestUrl.protocol ||
        parsedOrigin.host !== localHost.host
      ) {
        return errorResponse(
          "origin_not_allowed",
          "This request origin is not allowed.",
          403,
        );
      }
    } catch {
      return errorResponse(
        "origin_not_allowed",
        "This request origin is not allowed.",
        403,
      );
    }
  }
  if (request.headers.get("sec-fetch-site") === "cross-site")
    return errorResponse(
      "origin_not_allowed",
      "This request origin is not allowed.",
      403,
    );
  const contentLength = Number(request.headers.get("content-length") || 0);
  if (contentLength > MAX_BODY_BYTES)
    return errorResponse(
      "too_large",
      "The request exceeds the 256 KB limit. Nothing was sent to the comparison service.",
      413,
    );
  try {
    const body = await request.arrayBuffer();
    if (body.byteLength > MAX_BODY_BYTES)
      return errorResponse(
        "too_large",
        "The request exceeds the 256 KB limit. Nothing was sent to the comparison service.",
        413,
      );
    return proxyBackend(path, {
      method: "POST",
      body,
      headers: { "content-type": contentType },
    });
  } catch {
    return errorResponse(
      "invalid_input",
      "The request body could not be read.",
      400,
    );
  }
}
