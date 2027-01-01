import * as Cookie from "@/data/cookie";
import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

const PROTECTED_PATTERNS = [
  "^/dashboard(/.*)?$",
  "^/identity/user(/.*)?$",
  "^/events(/.*)?$",
  "^/calendars(/.*)?$",
  "^/search(/.*)?$",
  "^/guests(/.*)?$",
  "^/reviews(/.*)?$",
  "^/event-types(/.*)?$",
  "^/workspace(/.*)?$",
  "^/onboarding(/.*)?$",
  "^/developer(/.*)?$",
];

// Routes that must work the same way whether the visitor is signed in or not -
// neither forced to sign in, nor bounced away for already having a session.
// The invite-accept flow needs both: an existing user clicking the link while
// logged in must land on the page, not get redirected to /workspace first.
// The public booking page needs the same thing: a host viewing/testing their
// own link, or any other signed-in Metton user booking with someone else,
// must not get bounced to /workspace just for having a session.
const NEUTRAL_PATTERNS = [
  "^/invitations(/.*)?$",
  "^/meet(/.*)?$",
  "^/manage(/.*)?$",
  "^/review(/.*)?$",
];

export async function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;
  // todo ::: check if multiple requests were made to cookie.verifyToken
  const hasToken = await Cookie.verifyToken();

  const isNeutralRoute = NEUTRAL_PATTERNS.some((pattern) =>
    new RegExp(pattern).test(pathname)
  );

  const isProtectedRoute = PROTECTED_PATTERNS.some((pattern) => {
    const regex = new RegExp(pattern);
    const matches = regex.test(pathname);
    return matches;
  });

  if (!isNeutralRoute && isProtectedRoute && !hasToken) {
    return NextResponse.redirect(new URL("/identity/signin", request.url));
  }

  if (!isNeutralRoute && !isProtectedRoute && hasToken) {
    return NextResponse.redirect(new URL("/workspace", request.url));
  }

  const headers = new Headers(request.headers);
  headers.set("x-current-path", request.nextUrl.pathname);

  return NextResponse.next({ headers });
}

export const config = {
  // widget.js is a public script that other websites load, and the demo page uses it: never redirect them or check a session
  matcher: ["/((?!api|_next/static|_next/image|favicon.ico|public|images|widget\\.js|widget-demo\\.html).*)"],
};
