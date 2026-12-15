import { expect, test, type Page } from "@playwright/test";

const suffix = Date.now().toString(36);
const students = `e2e_students_${suffix}`;
const indexed = `e2e_index_${suffix}`;

async function setSql(page: Page, sql: string): Promise<void> {
  const textarea = page.locator("textarea.inputarea");
  await expect(textarea).toBeAttached({ timeout: 15_000 });
  await textarea.focus();
  await page.keyboard.press("ControlOrMeta+A");
  await page.keyboard.insertText(sql);
}

async function run(page: Page, sql: string): Promise<void> {
  await setSql(page, sql);
  await page.getByRole("button", { name: /run query/i }).click();
}

test("creates a table, inserts rows and inspects execution", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByText("QueryCraft")).toBeVisible();

  await run(
    page,
    `CREATE TABLE ${students} (id INTEGER PRIMARY KEY, name TEXT, gpa FLOAT);`,
  );
  await expect(page.locator(".write-title")).toHaveText(
    `table '${students}' created`,
  );
  await expect(
    page.getByRole("button", { name: students, exact: true }),
  ).toBeVisible();

  await run(
    page,
    `INSERT INTO ${students} (id, name, gpa) VALUES (1, 'Ada', 3.9), (2, 'Grace', 3.8);`,
  );
  await expect(page.locator(".write-title")).toHaveText("2 row(s) inserted");

  await run(page, `SELECT * FROM ${students} ORDER BY id;`);
  await expect(page.getByRole("cell", { name: "Ada" })).toBeVisible();
  await expect(page.getByRole("cell", { name: "Grace" })).toBeVisible();
  await expect(page.locator(".statusbar")).toContainText("SELECT · 2 rows");

  await page.getByRole("tab", { name: "Execution" }).click();
  await expect(
    page.locator(".metric", { hasText: "Rows scanned" }),
  ).toContainText("2");
  await expect(page.locator(".metric", { hasText: "Index" })).toContainText(
    "Full scan",
  );
});

test("uses the primary key index for equality lookups", async ({ page }) => {
  await page.goto("/");

  await run(
    page,
    `CREATE TABLE ${indexed} (id INTEGER PRIMARY KEY, name TEXT);`,
  );
  await expect(page.locator(".write-title")).toHaveText(
    `table '${indexed}' created`,
  );

  await run(
    page,
    `INSERT INTO ${indexed} (id, name) VALUES (1, 'Ada'), (2, 'Grace');`,
  );
  await expect(page.locator(".write-title")).toHaveText("2 row(s) inserted");

  await run(page, `SELECT * FROM ${indexed} WHERE id = 2;`);
  await expect(page.locator(".data-table tbody tr")).toHaveCount(1);
  await expect(page.getByRole("cell", { name: "Grace" })).toBeVisible();

  await page.getByRole("tab", { name: "Execution" }).click();
  await expect(page.locator(".metric", { hasText: "Index" })).toContainText(
    "PRIMARY KEY (id)",
  );
  await expect(
    page.locator(".metric", { hasText: "Rows scanned" }),
  ).toContainText("1");
});

test("surfaces engine errors with their code", async ({ page }) => {
  await page.goto("/");

  await run(page, "SELECT * FROM definitely_missing;");

  const banner = page.locator(".error-banner");
  await expect(banner).toContainText("TABLE_NOT_FOUND");
  await expect(banner).toContainText("does not exist");
  await expect(page.locator(".statusbar")).toContainText(
    "error · TABLE_NOT_FOUND",
  );
});
