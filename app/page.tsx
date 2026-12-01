import { readFile } from "node:fs/promises";
import path from "node:path";
import { DashboardClient } from "@/components/DashboardClient";
import type { SnapshotData } from "@/lib/types";

export const dynamic = "force-static";

export default async function HomePage() {
  const filePath = path.join(process.cwd(), "public", "data", "snapshot.json");
  const snapRaw = await readFile(filePath, "utf-8");
  const initialSnapshot = JSON.parse(snapRaw) as SnapshotData;

  return <DashboardClient initialSnapshot={initialSnapshot} />;
}
