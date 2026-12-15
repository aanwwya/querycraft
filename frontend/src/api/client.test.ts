import { afterEach, describe, expect, it, vi } from "vitest";
import { api, ApiError } from "./client";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("api client", () => {
  it("returns parsed json for a successful request", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(jsonResponse({ status: "ok", tables: 2 }));

    await expect(api.health()).resolves.toEqual({ status: "ok", tables: 2 });
    expect(fetchMock).toHaveBeenCalledWith("/api/health", undefined);
  });

  it("posts sql to the query endpoint", async () => {
    const payload = {
      ok: true,
      statement_type: "SELECT",
      columns: ["n"],
      rows: [{ n: 1 }],
      row_count: 1,
      message: "1 row(s) returned",
      execution: {
        duration_ms: 0.1,
        plan_steps: ["validate statement"],
        rows_scanned: 1,
        index_used: null,
      },
    };

    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(jsonResponse(payload));

    await expect(api.runQuery("SELECT 1;")).resolves.toEqual(payload);

    const [, init] = fetchMock.mock.calls[0];
    expect(init).toMatchObject({
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sql: "SELECT 1;" }),
    });
  });

  it("maps structured engine errors to ApiError", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      jsonResponse(
        {
          ok: false,
          error: {
            code: "TABLE_NOT_FOUND",
            message: "table 'x' does not exist",
          },
        },
        400,
      ),
    );

    let error: unknown;
    try {
      await api.listTables();
    } catch (caught) {
      error = caught;
    }

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      code: "TABLE_NOT_FOUND",
      message: "table 'x' does not exist",
    });
  });

  it("falls back when the error body is not json", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response("boom", { status: 502 }),
    );

    await expect(api.health()).rejects.toMatchObject({
      code: "REQUEST_FAILED",
      message: "request failed with status 502",
    });
  });

  it("encodes table names in the schema path", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(
        jsonResponse({ name: "a b", columns: [], row_count: 0 }),
      );

    await api.getSchema("a b");
    expect(fetchMock.mock.calls[0][0]).toBe("/api/tables/a%20b");
  });
});
