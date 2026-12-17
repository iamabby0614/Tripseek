import { beforeEach, afterEach, expect, it, vi } from "vitest";

const form = {
  origin: "台北 (TPE)",
  country: "日本",
  start: "2099-12-01",
  end: "2099-12-05",
  days: 5,
  budget: 10000,
};
beforeEach(() => {
  vi.resetModules();
  vi.stubEnv("VITE_DATA_MODE", "api");
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});
it("filters explicitly labeled examples by airfare without claiming selected-date quotes", async () => {
  const { demoSearch } = await import("./demoFallback");
  const result = demoSearch(form);
  expect(result).toMatchObject({
    demo: true,
    partial: false,
    pending_count: 0,
    search_status: "complete",
  });
  expect(result.destinations).toHaveLength(1);
  expect(result.destinations[0]).toMatchObject({
    id: 1,
    price: 9800,
    is_demo: true,
    source: "demo-catalog",
  });
  expect(result.notice).toBe("展示模式");
  expect(demoSearch({ ...form, budget: 9799 }).destinations).toEqual([]);
});
it("provides all 30 complete example destinations without calling a server", async () => {
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  vi.stubEnv("VITE_DATA_MODE", "demo");
  const { searchBudgetTrips, askAssistant } = await import("./travel");
  const result = await searchBudgetTrips({
    ...form,
    country: "",
    budget: 100000,
  });
  expect(result.destinations).toHaveLength(30);
  expect(new Set(result.destinations.map((d) => d.id)).size).toBe(30);
  const answer = await askAssistant("第一次自由行適合去哪裡？", null);
  expect(answer.demo).toBe(true);
  expect(answer.answer).toContain("非即時 AI 生成");
  expect(fetch).not.toHaveBeenCalled();
});
it("replaces the entire quota-limited result with examples instead of mixing prices", async () => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValue({
        ok: true,
        json: async () => ({
          budget_type: "airfare",
          demo: false,
          partial: true,
          search_status: "failed",
          fallback_reason: "quota",
          destinations: [{ id: 1, price: 123 }],
          comparisons: [],
        }),
      }),
  );
  const { searchBudgetTrips } = await import("./travel");
  const result = await searchBudgetTrips(form);
  expect(result.demo).toBe(true);
  expect(result.destinations[0].price).toBe(9800);
  expect(result.destinations.every((d) => d.is_demo)).toBe(true);
});
it("supports a static host returning HTML and avoids immediately retrying the unavailable API", async () => {
  const fetch = vi.fn().mockResolvedValue({
    ok: true,
    json: async () => {
      throw new SyntaxError("HTML");
    },
  });
  vi.stubGlobal("fetch", fetch);
  const { searchBudgetTrips } = await import("./travel");
  expect((await searchBudgetTrips(form)).demo).toBe(true);
  expect((await searchBudgetTrips({ ...form, budget: 20000 })).demo).toBe(true);
  expect(fetch).toHaveBeenCalledTimes(1);
});
it("can fall back when quota runs out during background progress", async () => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          budget_type: "airfare",
          demo: false,
          partial: true,
          pending_count: 1,
          search_status: "running",
          search_id: "example-progress",
          destinations: [],
          comparisons: [],
        }),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          budget_type: "airfare",
          demo: false,
          partial: true,
          pending_count: 0,
          search_status: "failed",
          fallback_reason: "quota",
          destinations: [],
          comparisons: [],
        }),
      }),
  );
  const { searchBudgetTrips, getBudgetProgress } = await import("./travel");
  await searchBudgetTrips(form);
  const result = await getBudgetProgress("example-progress", 10000);
  expect(result.demo).toBe(true);
  expect(result.destinations[0].id).toBe(1);
});
it("does not mask invalid input as a successful demo search", async () => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValue({
        ok: false,
        status: 400,
        json: async () => ({ error: "出發日期不可早於今天。" }),
      }),
  );
  const { searchBudgetTrips } = await import("./travel");
  await expect(searchBudgetTrips(form)).rejects.toThrow("出發日期");
});
it("falls back for streamed AI quota errors with a clearly labeled prepared answer", async () => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValue({
        ok: false,
        status: 429,
        json: async () => ({ error: "額度不足" }),
      }),
  );
  const { askAssistant } = await import("./travel");
  const result = await askAssistant(
    "第一次自由行適合去哪裡？",
    null,
    [],
    vi.fn(),
  );
  expect(result.demo).toBe(true);
  expect(result.answer).toContain("大阪");
  expect(result.answer).toContain("預先準備");
});
it("does not invent current safety information in demo answers", async () => {
  const { demoAnswer } = await import("./demoFallback");
  expect(demoAnswer("現在去日本安全嗎？").answer).toContain("無法查核");
  expect(demoAnswer("Where should I go first?", "en").answer).toContain(
    "not a live AI answer",
  );
});
it("provides a labeled guide template on a static host without pretending to personalize it", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")));
  const { createPinia } = await import("pinia");
  const { useGuidesStore } = await import("../stores/guides");
  const store = useGuidesStore(createPinia());
  store.form.country = "日本";
  store.form.days = 5;
  await store.generate();
  expect(store.error).toBe("");
  expect(store.result.demo).toBe(true);
  expect(store.result.answer).toContain("非即時 AI 生成");
  expect(store.result.answer).toContain("未依所選日期");
});
