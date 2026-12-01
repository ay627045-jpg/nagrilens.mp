import { readFile } from "node:fs/promises";
import path from "node:path";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { CitizenPortalClient, type PublicAreaAction } from "@/components/CitizenPortalClient";
import { SESSION_COOKIE, verifySessionToken } from "@/lib/auth";
import type { SnapshotData } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function CitizenPortalPage() {
  const cookieStore = await cookies();
  const session = await verifySessionToken(cookieStore.get(SESSION_COOKIE)?.value);
  if (!session) redirect("/login?next=/user");
  if (session.role !== "Citizen") redirect("/officer");

  const snapPath = path.join(process.cwd(), "public", "data", "snapshot.json");
  const snap = JSON.parse(await readFile(snapPath, "utf-8")) as SnapshotData;

  // Strip internal officer notes, audit logs, and intervention controls before sending to citizen client
  const publicActions: PublicAreaAction[] = snap.interventions.map((iv) => ({
    district: iv.district,
    block_ward: iv.block_ward,
    department: iv.department,
    root_cause_type: iv.root_cause_type,
    recommended_action: iv.recommended_action,
    action_status: iv.action_status,
  }));

  return (
    <CitizenPortalClient
      userName={session.name}
      defaultDistrict={session.scopeDistrict ?? "Bhopal"}
      areaRows={snap.geospatial}
      areaActions={publicActions}
    />
  );
}
