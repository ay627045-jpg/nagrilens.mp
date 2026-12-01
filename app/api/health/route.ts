import { readFile } from "node:fs/promises";
import path from "node:path";
import { NextResponse } from "next/server";
import type { SnapshotData } from "@/lib/types";

export async function GET() {
  try {
    const filePath = path.join(process.cwd(), "public", "data", "snapshot.json");
    const raw = await readFile(filePath, "utf-8");
    const snap = JSON.parse(raw) as SnapshotData;
    return NextResponse.json({
      status: "ok",
      shadow_mode: snap.overview.shadow_mode,
      data_mode: "synthetic_deidentified",
      model_version: snap.overview.model_version,
      total_grievances: snap.overview.total_grievances,
      clusters_count: snap.overview.clusters_count,
      alerts_count: snap.overview.alerts_count,
    });
  } catch {
    return NextResponse.json({ status: "error" }, { status: 500 });
  }
}
