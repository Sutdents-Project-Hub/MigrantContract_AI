import { NextResponse, type NextRequest } from "next/server";
import { hasSiteAccess, SITE_COOKIE, siteAccessMode, siteUnavailable, unauthorized } from "./lib/site-access";

export function proxy(request: NextRequest) {
  const mode = siteAccessMode();
  if (mode === "disabled") return NextResponse.next();
  const { pathname } = request.nextUrl;
  const api = pathname === "/api" || pathname.startsWith("/api/");
  if (mode === "incomplete") return siteUnavailable(api);
  if (pathname === "/login" || pathname === "/login/session") return NextResponse.next();

  if (hasSiteAccess(request.cookies.get(SITE_COOKIE)?.value)) {
    const response = NextResponse.next();
    response.headers.set("Cache-Control", "private, no-store");
    return response;
  }
  if (api) return unauthorized();
  return NextResponse.redirect(new URL("/login", request.url), {
    status: 303,
    headers: { "Cache-Control": "private, no-store" },
  });
}

// The sign-in page shares the framework's stylesheet and icon.
export const config = { matcher: "/((?!_next/static/|icon\\.svg$).*)" };
