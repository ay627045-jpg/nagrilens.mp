import { scryptSync, timingSafeEqual } from "node:crypto";
import type { AuthRole } from "@/lib/types";

export interface DemoAccountRecord {
  email: string;
  name: string;
  role: AuthRole;
  scopeDistrict: string | null;
  scopeDepartment: string | null;
  passwordHash: string;
}

export interface DemoAccountHint {
  email: string;
  demoPassword: string;
  role: AuthRole;
  scopeLabel: string;
}

const AUTH_ACCOUNTS: DemoAccountRecord[] = [
  {
    email: "admin@demo",
    name: "MP State Command Admin",
    role: "State Admin",
    scopeDistrict: null,
    scopeDepartment: null,
    passwordHash: "nagrilens-salt-0:020099da8b5e4705c32a05e16ee6a783dfc0351a57371ede752a2a2cd8139fcf",
  },
  {
    email: "officer@demo",
    name: "Bhopal District Nodal Officer",
    role: "District Officer",
    scopeDistrict: "Bhopal",
    scopeDepartment: null,
    passwordHash: "nagrilens-salt-1:6821f0eff90bad51074e72bcce884cded07aa918f00e7b8a181f8d3cffc38b72",
  },
  {
    email: "phed@demo",
    name: "PHED State Department Officer",
    role: "Department Officer",
    scopeDistrict: null,
    scopeDepartment: "PHED",
    passwordHash: "nagrilens-salt-2:ed94affba673a23170116bb2ff18b37659451c957b8ec8e9cd0fd45760ed7d37",
  },
  {
    email: "citizen@demo",
    name: "MP Citizen Demo Account",
    role: "Citizen",
    scopeDistrict: "Bhopal",
    scopeDepartment: null,
    passwordHash: "nagrilens-salt-3:6ef2fa0adce9dd0b988406ff88cc1baf91873c4a6b67f28d6998d597e69c350b",
  },
];

// Visible synthetic demo hints for judges evaluating /login (non-production)
export const DEMO_ACCOUNT_HINTS: DemoAccountHint[] = [
  {
    email: "admin@demo",
    demoPassword: "admin123",
    role: "State Admin",
    scopeLabel: "All 18 MP Districts & 7 Depts (/officer)",
  },
  {
    email: "officer@demo",
    demoPassword: "officer123",
    role: "District Officer",
    scopeLabel: "Bhopal District Only (/officer)",
  },
  {
    email: "phed@demo",
    demoPassword: "phed123",
    role: "Department Officer",
    scopeLabel: "PHED Department Only (/officer)",
  },
  {
    email: "citizen@demo",
    demoPassword: "citizen123",
    role: "Citizen",
    scopeLabel: "Simple Area Status View (/user)",
  },
];

export function verifySaltedScrypt(password: string, storedHash: string): boolean {
  const [salt, expectedHex] = storedHash.split(":");
  if (!salt || !expectedHex) return false;
  const derived = scryptSync(password, salt, 32);
  const expected = Buffer.from(expectedHex, "hex");
  if (derived.length !== expected.length) return false;
  return timingSafeEqual(derived, expected);
}

export function authenticateDemoCredentials(
  email: string,
  password: string,
): DemoAccountRecord | null {
  const normalized = email.trim().toLowerCase();
  const account = AUTH_ACCOUNTS.find((a) => a.email === normalized);
  if (!account) return null;
  if (!verifySaltedScrypt(password, account.passwordHash)) return null;
  return account;
}
