import fs from "node:fs";
import path from "node:path";
import type { Metadata } from "next";
import { CityExperience } from "@/components/CityExperience";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "The City That Forgot Plato",
  description:
    "An archive case: erase Plato's books and see what the surviving testimony can still put on the plaque.",
};

export default function CityPage() {
  const file = path.join(process.cwd(), "data", "city", "case.json");
  const data = JSON.parse(fs.readFileSync(file, "utf8"));
  return <CityExperience data={data} />;
}
