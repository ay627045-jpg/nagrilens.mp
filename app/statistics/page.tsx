import { readFile } from "node:fs/promises";
import path from "node:path";
import type { Metadata } from "next";
import { StatisticsClient } from "@/components/StatisticsClient";
import type { SnapshotData } from "@/lib/types";

export const dynamic = "force-static";

export const metadata: Metadata = {
  title: "Statistics & Analytics — Nagrilens MP (CM Helpline 181)",
  description:
    "Department, district, monthly, category, and SLA statistics with Madhya Pradesh district choropleth.",
};

export default async function StatisticsPage() {
  const filePath = path.join(process.cwd(), "public", "data", "snapshot.json");
  const snapshot = JSON.parse(await readFile(filePath, "utf-8")) as SnapshotData;
  return <StatisticsClient snapshot={snapshot} />;
}
