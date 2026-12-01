import { readFile } from "node:fs/promises";
import path from "node:path";
import { DashboardClient } from "@/components/DashboardClient";
import type { MpGeoJson, SnapshotData } from "@/lib/types";

export const dynamic = "force-static";

export default async function HomePage() {
  const dataDir = path.join(process.cwd(), "public", "data");
  const [snapRaw, geoRaw] = await Promise.all([
    readFile(path.join(dataDir, "snapshot.json"), "utf-8"),
    readFile(path.join(dataDir, "mp_districts.geojson"), "utf-8"),
  ]);

  const initialSnapshot = JSON.parse(snapRaw) as SnapshotData;
  const initialGeojson = JSON.parse(geoRaw) as MpGeoJson;

  return <DashboardClient initialSnapshot={initialSnapshot} initialGeojson={initialGeojson} />;
}
