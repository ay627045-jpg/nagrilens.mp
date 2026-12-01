import { NextResponse } from "next/server";
import { getRedirectForRole, SESSION_COOKIE, signSessionToken } from "@/lib/auth";
import { authenticateDemoCredentials } from "@/lib/authAccounts";

export async function POST(req: Request) {
  try {
    const body = (await req.json()) as { email?: string; password?: string };
    const account = authenticateDemoCredentials(body.email ?? "", body.password ?? "");
    if (!account) {
      return NextResponse.json(
        { ok: false, error: "Invalid email or password for synthetic demo accounts." },
        { status: 401 },
      );
    }

    const sessionData = {
      email: account.email,
      name: account.name,
      role: account.role,
      scopeDistrict: account.scopeDistrict,
      scopeDepartment: account.scopeDepartment,
      isGuest: false,
    };
    const token = await signSessionToken(sessionData);
    const redirectTo = getRedirectForRole(account.role);

    const res = NextResponse.json({ ok: true, redirectTo, session: sessionData });
    res.cookies.set(SESSION_COOKIE, token, {
      httpOnly: true,
      sameSite: "lax",
      secure: process.env.NODE_ENV === "production",
      path: "/",
      maxAge: 60 * 60 * 8,
    });
    return res;
  } catch {
    return NextResponse.json({ ok: false, error: "Invalid request payload." }, { status: 400 });
  }
}
