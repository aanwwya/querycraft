import { mkdir, readdir, rm } from "node:fs/promises";
import path from "node:path";

export default async function globalSetup(): Promise<void> {
  const dataDir = path.resolve(process.cwd(), ".e2e-data");
  await mkdir(dataDir, { recursive: true });

  const entries = await readdir(dataDir);
  await Promise.all(
    entries
      .filter((name) => name.endsWith(".json"))
      .map((name) => rm(path.join(dataDir, name), { force: true })),
  );
}
