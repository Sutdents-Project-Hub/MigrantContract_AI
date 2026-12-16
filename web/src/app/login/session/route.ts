import { setTimeout as delay } from "node:timers/promises";
import { NextResponse } from "next/server";
import { checkPostOrigin } from "@/lib/backend-proxy";
import { issueSession, SESSION_SECONDS, SITE_COOKIE, siteAccessMode, siteUnavailable } from "@/lib/site-access";

export async function POST(request: Request) {
  const mode = siteAccessMode();
  if (mode === "incomplete") return siteUnavailable(false);
  if (mode === "disabled") return new Response(null, { status: 404 });
  const denied = checkPostOrigin(request);
  if (denied) return denied;

  const type = request.headers.get("content-type")?.split(";")[0].trim();
  const length = Number(request.headers.get("content-length"));
  let token = null;
  if (type === "application/x-www-form-urlencoded" && length > 0 && length <= 8192) {
    const form = new URLSearchParams(await request.text());
    const values = form.getAll("password");
    if (values.length === 1) token = issueSession(values[0]);
  }
  if (!token) await delay(750);
  const response = new NextResponse(null, {
    status: 303,
    headers: { Location: token ? "/" : "/login?error=1", "Cache-Control": "private, no-store" },
  });
  if (token) {
    response.cookies.set(SITE_COOKIE, token, {
      httpOnly: true, secure: true, sameSite: "lax", path: "/", maxAge: SESSION_SECONDS,
    });
  }
  return response;
}
