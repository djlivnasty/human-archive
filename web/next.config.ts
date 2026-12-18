import type { NextConfig } from "next";
import fs from "node:fs";
import path from "node:path";

// Local dev: reuse the repo-root .env (never committed, never sent to the client).
const rootEnv = path.join(process.cwd(), "..", ".env");
if (fs.existsSync(rootEnv)) {
  for (const line of fs.readFileSync(rootEnv, "utf8").split("\n")) {
    const match = line.match(/^\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$/);
    if (match && !process.env[match[1]]) {
      process.env[match[1]] = match[2].replace(/^["']|["']$/g, "");
    }
  }
}

const nextConfig: NextConfig = {
  // Archive packs stay server-side; never uploaded from the browser.
  // Globs cannot leave the project root, so deployment copies packs into
  // web/data/packs (see web/README.md); local dev reads ../data/packs.
  outputFileTracingIncludes: {
    "/api/**": ["./data/**"],
    "/city": ["./data/city/**"],
  },
};

export default nextConfig;
