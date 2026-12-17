import { afterEach, expect, it, vi } from "vitest";
import { searchBudgetTrips } from "./travel";
afterEach(() => vi.unstubAllGlobals());
const form = {
  origin: "台北 (TPE)",
  country: "日本",
  start: "2099-02-01",
  end: "2099-02-05",
  budget: 40000,
};
const result = {
  budget_type: "airfare",
  destinations: [{ id: 1, status: "fits", price: 30000, currency: "TWD" }],
  comparisons: [],
  partial: false,
  demo: false,
};
it("rejects untrusted demonstration payloads instead of bypassing real-fare validation", async () => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValue({
        ok: true,
        json: async () => ({ ...result, demo: true }),
      }),
  );
  await expect(
    searchBudgetTrips({ ...form, start: "2099-06-01", end: "2099-06-05" }),
  ).rejects.toThrow("機票資料不完整");
});
it("shares simultaneous searches and reuses fresh completed results without sharing mutable objects", async () => {
  let finish;
  const fetch = vi.fn().mockReturnValue(
    new Promise((resolve) => {
      finish = resolve;
    }),
  );
  vi.stubGlobal("fetch", fetch);
  const first = searchBudgetTrips(form),
    second = searchBudgetTrips(form);
  expect(fetch).toHaveBeenCalledTimes(1);
  finish({ ok: true, json: async () => result });
  const [a, b] = await Promise.all([first, second]);
  a.destinations[0].price = 1;
  expect(b.destinations[0].price).toBe(30000);
  expect((await searchBudgetTrips(form)).destinations[0].price).toBe(30000);
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(JSON.parse(fetch.mock.calls[0][1].body).budget_type).toBe("airfare");
});
it("rejects a total-trip response instead of treating its total as airfare", async () => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValue({
        ok: true,
        json: async () => ({
          demo: false,
          destinations: [{ status: "fits", total: 30000 }],
          comparisons: [],
        }),
      }),
  );
  await expect(
    searchBudgetTrips({ ...form, start: "2099-04-01", end: "2099-04-05" }),
  ).rejects.toThrow("機票資料不完整");
});
it("does not freeze partial or failed results in the browser cache", async () => {
  const fetch = vi
    .fn()
    .mockResolvedValue({
      ok: true,
      json: async () => ({ ...result, partial: true }),
    });
  vi.stubGlobal("fetch", fetch);
  const query = { ...form, start: "2099-03-01", end: "2099-03-05" };
  await searchBudgetTrips(query);
  await searchBudgetTrips(query);
  expect(fetch).toHaveBeenCalledTimes(2);
});
it("never caches a pending response even if its partial flag is missing", async () => {
  const fetch = vi
    .fn()
    .mockResolvedValue({
      ok: true,
      json: async () => ({
        ...result,
        pending_count: 1,
        search_status: "running",
      }),
    });
  vi.stubGlobal("fetch", fetch);
  const query = { ...form, start: "2099-05-01", end: "2099-05-05" };
  await searchBudgetTrips(query);
  await searchBudgetTrips(query);
  expect(fetch).toHaveBeenCalledTimes(2);
});
