import { mkdir } from "node:fs/promises";
import path from "node:path";
import { expect, test } from "@playwright/test";

test.skip(!process.env.CAPTURE_SCREENSHOTS, "screenshot capture is opt-in");

const outputDir = path.resolve(process.cwd(), "..", "docs", "screenshots");

const seed = [
  "CREATE TABLE students (id INTEGER PRIMARY KEY, name TEXT, gpa FLOAT, active BOOLEAN);",
  `INSERT INTO students (id, name, gpa, active) VALUES
     (1, 'Ada Lovelace', 3.92, TRUE),
     (2, 'Grace Hopper', 3.88, TRUE),
     (3, 'Alan Turing', 3.75, FALSE),
     (4, 'Katherine Johnson', 3.81, TRUE),
     (5, 'Linus Torvalds', 3.20, FALSE);`,
  "CREATE TABLE courses (id INTEGER PRIMARY KEY, title TEXT, credits INTEGER);",
  `INSERT INTO courses (id, title, credits) VALUES
     (1, 'Databases', 4),
     (2, 'Algorithms', 4),
     (3, 'Compilers', 3);`,
];

async function setSql(
  page: import("@playwright/test").Page,
  sql: string,
): Promise<void> {
  const textarea = page.locator("textarea.inputarea");
  await expect(textarea).toBeAttached({ timeout: 15_000 });
  await textarea.focus();
  await page.keyboard.press("ControlOrMeta+A");
  await page.keyboard.insertText(sql);
}

test("capture documentation screenshots", async ({ page, request }) => {
  await mkdir(outputDir, { recursive: true });

  for (const sql of seed) {
    const response = await request.post("/api/query", { data: { sql } });
    expect(response.ok()).toBeTruthy();
  }

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await expect(
    page.getByRole("button", { name: "students", exact: true }),
  ).toBeVisible();

  await page.getByRole("button", { name: /toggle students columns/i }).click();

  await setSql(
    page,
    "SELECT id, name, gpa, active FROM students ORDER BY gpa DESC;",
  );
  await page.getByRole("button", { name: /run query/i }).click();
  await expect(page.getByRole("cell", { name: "Ada Lovelace" })).toBeVisible();
  await page.screenshot({
    path: path.join(outputDir, "app-overview.png"),
  });

  await setSql(page, "SELECT * FROM students WHERE id = 3;");
  await page.getByRole("button", { name: /run query/i }).click();
  await page.getByRole("tab", { name: "Execution" }).click();
  await expect(page.locator(".metric", { hasText: "Index" })).toContainText(
    "PRIMARY KEY (id)",
  );
  await page.screenshot({
    path: path.join(outputDir, "execution-plan.png"),
  });
});
