import { readFile } from "node:fs/promises";
import path from "node:path";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { DashboardClient } from "@/components/DashboardClient";
import { SESSION_COOKIE, verifySessionToken } from "@/lib/auth";
import type { SnapshotData } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function OfficerDashboardPage() {
  const cookieStore = await cookies();
  const session = await verifySessionToken(cookieStore.get(SESSION_COOKIE)?.value);
  if (!session) redirect("/login?next=/officer");
  if (session.role === "Citizen") redirect("/user");

  const snapPath = path.join(process.cwd(), "public", "data", "snapshot.json");
  const snap = JSON.parse(await readFile(snapPath, "utf-8")) as SnapshotData;

  return <DashboardClient initialSnapshot={snap} initialSession={session} />;
}
