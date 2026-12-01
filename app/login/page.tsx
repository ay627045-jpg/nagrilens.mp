import type { Metadata } from "next";
import { LoginClient } from "@/components/LoginClient";
import { DEMO_ACCOUNT_HINTS } from "@/lib/authAccounts";

export const metadata: Metadata = {
  title: "Sign In — Nagrilens MP (CM Helpline 181)",
  description: "Role-based demo login and Judge Guest mode for Nagrilens MP.",
};

export default function LoginPage() {
  return <LoginClient demoAccounts={DEMO_ACCOUNT_HINTS} />;
}
