import { NextResponse } from "next/server";
import { SESSION_COOKIE, signSessionToken } from "@/lib/auth";

export async function POST() {
  const sessionData = {
    email: "judge@demo",
    name: "Guest / Judge Demo Officer",
    role: "State Admin" as const,
    scopeDistrict: null,
    scopeDepartment: null,
    isGuest: true,
  };
  const token = await signSessionToken(sessionData);
  const res = NextResponse.json({ ok: true, redirectTo: "/officer", session: sessionData });
  res.cookies.set(SESSION_COOKIE, token, {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    path: "/",
    maxAge: 60 * 60 * 8,
  });
  return res;
}
