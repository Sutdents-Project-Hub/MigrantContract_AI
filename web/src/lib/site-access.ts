import { createHash, createHmac, randomBytes, timingSafeEqual } from "node:crypto";

export const SITE_COOKIE = "__Host-migrant-site";
export const SESSION_SECONDS = 12 * 60 * 60;

export function siteAccessMode() {
  const password = process.env.SITE_PASSWORD;
  if (process.env.VERCEL !== "1" && !password) return "disabled";
  if (!password?.trim() || !process.env.SITE_SESSION_SECRET?.trim()) return "incomplete";
  return "required";
}

export function siteUnavailable(api: boolean) {
  console.error("Site access requires nonblank SITE_PASSWORD and SITE_SESSION_SECRET.");
  const init = { status: 503, headers: { "Cache-Control": "private, no-store" } };
  return api
    ? Response.json({ code: "site_not_configured" }, init)
    : new Response("網站設定未完成 · Site configuration is incomplete.", init);
}

function digest(value: string) {
  return createHash("sha256").update(value).digest();
}

function signature(payload: string) {
  const secret = process.env.SITE_SESSION_SECRET;
  const password = process.env.SITE_PASSWORD;
  if (!secret?.trim() || !password?.trim()) return null;
  // Password rotation must invalidate existing sessions as well as new logins.
  const key = createHmac("sha256", secret).update("migrant-site-v1\0").update(password).digest();
  return createHmac("sha256", key).update(payload).digest("base64url");
}

export function issueSession(password: string) {
  const expected = process.env.SITE_PASSWORD;
  if (!expected || !timingSafeEqual(digest(password), digest(expected))) return null;
  const expiry = Math.floor(Date.now() / 1000) + SESSION_SECONDS;
  const payload = `${expiry}.${randomBytes(16).toString("base64url")}`;
  const mac = signature(payload);
  return mac ? `${payload}.${mac}` : null;
}

export function hasSiteAccess(token?: string) {
  const match = /^(\d{10})\.([\w-]{22})\.([\w-]{43})$/.exec(token ?? "");
  if (!match) return false;
  const now = Math.floor(Date.now() / 1000);
  const expiry = Number(match[1]);
  if (expiry <= now || expiry > now + SESSION_SECONDS) return false;
  const mac = signature(`${match[1]}.${match[2]}`);
  return mac !== null && timingSafeEqual(Buffer.from(mac), Buffer.from(match[3]));
}

export function unauthorized() {
  return Response.json({ code: "unauthorized" }, {
    status: 401,
    headers: { "Cache-Control": "private, no-store" },
  });
}
