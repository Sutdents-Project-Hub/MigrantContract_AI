import { cookies } from "next/headers";
import { hasSiteAccess, SITE_COOKIE, siteAccessMode, siteUnavailable, unauthorized } from "./site-access";
import { NextResponse } from "next/server";

const MAX_BODY_BYTES = 256 * 1024;
// Loopback for local runs; "backend" is the internal Compose service name (not published).
const BACKEND_HOSTS = ["127.0.0.1", "localhost", "[::1]", "backend"];
// Live mode may run extraction and the optional V0 comparison; the backend enforces its own provider timeout.
// MIGRANT_PROXY_TIMEOUT_SECONDS lets the local Codex CLI recording setup wait longer.
const BACKEND_TIMEOUT_MS = (() => {
  const seconds = Number(process.env.MIGRANT_PROXY_TIMEOUT_SECONDS);
  return Number.isFinite(seconds) && seconds >= 30 && seconds <= 600 ? seconds * 1000 : 140_000;
})();
const baseUrl = () => {
  // Only the server-side service binding may target a non-local host.
  const binding = process.env.MIGRANT_BACKEND_URL;
  const value = (
    binding || process.env.BACKEND_BASE_URL || "http://127.0.0.1:8000"
  ).replace(/\/$/, "");
  const url = new URL(value);
  if (
    (binding
      ? !["http:", "https:"].includes(url.protocol)
      : url.protocol !== "http:" || !BACKEND_HOSTS.includes(url.hostname)) ||
    url.search ||
    url.hash ||
    url.username ||
    url.password
  ) {
    throw new Error("Invalid comparison service URL.");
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
  const mode = siteAccessMode();
  if (mode === "incomplete") return siteUnavailable(true);
  if (mode === "required" && !hasSiteAccess((await cookies()).get(SITE_COOKIE)?.value)) {
    return unauthorized();
  }
  try {
    const response = await fetch(`${baseUrl()}${path}`, {
      ...init,
      redirect: "error",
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

export function checkPostOrigin(request: Request) {
  const requestUrl = new URL(request.url);
  const binding = Boolean(process.env.MIGRANT_BACKEND_URL);
  // vercel dev --local sends an internal Host and forwards the public port.
  const devHost = binding && process.env.VERCEL_ENV === "development"
    ? request.headers.get("x-forwarded-host") : null;
  const host = devHost || request.headers.get("host") || requestUrl.host;
  const protocol = binding && request.headers.get("x-forwarded-proto") === "https"
    ? "https:" : requestUrl.protocol;
  let localHost: URL;
  try {
    localHost = new URL(`${protocol}//${host}`);
  } catch {
    return errorResponse(
      "origin_not_allowed",
      "This request host is not allowed.",
      403,
    );
  }
  const loopback = protocol === "http:" &&
    ["127.0.0.1", "localhost", "[::1]"].includes(localHost.hostname);
  const hosted = binding && protocol === "https:";
  if ((!loopback && !hosted) || localHost.host !== host.toLowerCase()) {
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
        parsedOrigin.protocol !== protocol ||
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
  return null;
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
  const denied = checkPostOrigin(request);
  if (denied) return denied;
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
    });
  } catch {
    return errorResponse(
      "invalid_input",
      "The request body could not be read.",
      400,
    );
  }
}
