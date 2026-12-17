import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { createPinia, setActivePinia, disposePinia } from "pinia";
import { useTravelStore } from "./travel";
import * as api from "../services/travel";
import { recommendDestinations } from "../services/recommendations";
vi.mock("../services/travel", () => ({
  getFavorites: vi.fn(),
  addFavorite: vi.fn(),
  removeFavorite: vi.fn(),
  askAssistant: vi.fn(),
  searchBudgetTrips: vi.fn(),
  getBudgetProgress: vi.fn(),
}));
let pinia;
beforeEach(() => {
  vi.resetAllMocks();
  pinia = createPinia();
  setActivePinia(pinia);
  api.getFavorites.mockResolvedValue([]);
  api.searchBudgetTrips.mockImplementation(async (form) => {
    const r = recommendDestinations(form);
    return {
      ...r,
      source: "round-trip-airfare",
      destinations: r.destinations.map((d) => ({
        ...d,
        kind: "flight",
        price: 5000 + d.id,
        currency: "TWD",
      })),
    };
  });
});
afterEach(() => {
  disposePinia(pinia);
  vi.unstubAllGlobals();
  vi.useRealTimers();
});
it("loads airfare on entry and keeps cards hidden while waiting", async () => {
  let finish;
  api.searchBudgetTrips.mockReturnValue(
    new Promise((resolve) => {
      finish = resolve;
    }),
  );
  const store = useTravelStore(),
    pending = store.initialize();
  await vi.waitFor(() =>
    expect(api.searchBudgetTrips).toHaveBeenCalledTimes(1),
  );
  expect(store.loading).toBe(true);
  expect(store.destinations).toEqual([]);
  finish({
    destinations: [{ id: 1, price: 8000, currency: "TWD", status: "fits" }],
    comparisons: [],
    pending_count: 0,
  });
  await pending;
  expect(store.destinations[0].price).toBe(8000);
  expect(store.loading).toBe(false);
});
it("reports unavailable airfare without showing unpriced cards when offline", async () => {
  api.getFavorites.mockRejectedValue(Error("offline"));
  api.searchBudgetTrips.mockRejectedValue(Error("offline"));
  const store = useTravelStore();
  await store.initialize();
  expect(store.destinations).toHaveLength(0);
  expect(store.error).toBe("offline");
});
it("searches the currently selected country", async () => {
  const store = useTravelStore();
  store.form.country = "日本";
  await store.search();
  expect(store.destinations.map((d) => d.city)).toEqual(["大阪"]);
  store.form.country = "韓國";
  await store.search();
  expect(store.destinations.map((d) => d.city)).toEqual(["首爾"]);
});
it("validates trip length and carries the requested dates into destination results", async () => {
  const store = useTravelStore();
  store.form.start = "2099-12-01";
  store.form.end = "2099-12-03";
  await store.search();
  expect(store.destinations[0].date).toBe("2099-12-01 → 2099-12-03");
  store.form.end = "2099-12-01";
  await store.search();
  expect(store.error).toContain("回程日期");
  expect(store.destinations).toEqual([]);
});
it("paginates locally without requesting a price or a flight", async () => {
  const store = useTravelStore();
  await store.search();
  expect(store.pageCount).toBe(8);
  store.setPage(2);
  expect(store.visibleDestinations[0].id).toBe(store.destinations[4].id);
});
it("keeps existing destination favorites and calls the normal save path", async () => {
  const store = useTravelStore();
  await store.search();
  const trip = store.destinations[0];
  api.getFavorites.mockResolvedValue([trip]);
  await store.toggleFavorite(trip);
  expect(api.addFavorite).toHaveBeenCalledWith(trip.id, undefined, trip);
  expect(store.favoriteIds.has(trip.id)).toBe(true);
});
it("updates hearts before the server responds and allows different cards to save together", async () => {
  const store = useTravelStore();
  await store.search();
  const [first, second] = store.destinations;
  const finish = new Map();
  api.addFavorite.mockImplementation(
    (id) => new Promise((resolve) => finish.set(id, resolve)),
  );
  const one = store.toggleFavorite(first);
  expect(store.favoriteIds.has(first.id)).toBe(true);
  expect(store.pendingFavoriteIds.has(first.id)).toBe(true);
  await store.toggleFavorite(first);
  const two = store.toggleFavorite(second);
  expect(store.favoriteIds.has(second.id)).toBe(true);
  expect(api.addFavorite).toHaveBeenCalledTimes(2);
  finish.get(second.id)({ ...second, source: "editorial-catalog" });
  await two;
  expect(store.pendingFavoriteIds.has(first.id)).toBe(true);
  expect(store.pendingFavoriteIds.has(second.id)).toBe(false);
  finish.get(first.id)(first);
  await one;
  expect(store.saved).toHaveLength(2);
  expect(api.getFavorites).not.toHaveBeenCalled();
});
it("rolls back only the failed heart while another save succeeds", async () => {
  const store = useTravelStore();
  await store.search();
  const [first, second] = store.destinations;
  let fail;
  api.addFavorite.mockImplementation((id) =>
    id === first.id
      ? new Promise((resolve, reject) => {
          fail = reject;
        })
      : Promise.resolve(second),
  );
  const one = store.toggleFavorite(first),
    two = store.toggleFavorite(second);
  await two;
  fail(Error("save rejected"));
  await one;
  expect(store.saved.map((item) => item.id)).toEqual([second.id]);
  expect(store.pendingFavoriteIds.size).toBe(0);
  expect(store.toast).toBe("save rejected");
});
it("removes a favorite immediately and restores it if deletion fails", async () => {
  const store = useTravelStore();
  await store.search();
  const trip = store.destinations[0];
  store.saved = [trip];
  let fail;
  api.removeFavorite.mockReturnValue(
    new Promise((resolve, reject) => {
      fail = reject;
    }),
  );
  const pending = store.toggleFavorite(trip);
  expect(store.saved).toEqual([]);
  fail(Error("delete rejected"));
  await pending;
  expect(store.saved).toEqual([trip]);
});
it("deduplicates list refreshes and prevents a stale list from undoing later changes", async () => {
  const store = useTravelStore();
  await store.search();
  const [first, second] = store.destinations;
  store.saved = [second];
  let finish;
  api.getFavorites.mockReturnValue(
    new Promise((resolve) => {
      finish = resolve;
    }),
  );
  const one = store.loadFavorites(),
    two = store.loadFavorites();
  expect(api.getFavorites).toHaveBeenCalledTimes(1);
  await store.toggleFavorite(first);
  await store.toggleFavorite(second);
  finish([second]);
  await Promise.all([one, two]);
  expect(store.saved.map((item) => item.id)).toEqual([first.id]);
  expect(api.getFavorites).toHaveBeenCalledTimes(1);
});
it("streams assistant text while keeping destination suggestions intact", async () => {
  api.askAssistant.mockImplementation(async (q, id, history, onDelta) => {
    onDelta("景點建議");
    return { answer: "完整建議" };
  });
  const store = useTravelStore();
  await store.search();
  await store.sendQuestion("大阪景點");
  expect(store.messages.at(-1).content).toBe("完整建議");
  expect(store.destinations).toHaveLength(30);
});
it("keeps the selected budget and dates when explicitly searching airfare", async () => {
  let resolve;
  api.searchBudgetTrips.mockReturnValue(
    new Promise((r) => {
      resolve = r;
    }),
  );
  const store = useTravelStore();
  await store.initialize(false);
  expect(api.searchBudgetTrips).not.toHaveBeenCalled();
  store.form.budget = "30000";
  store.form.start = "2099-12-01";
  store.form.end = "2099-12-05";
  const pending = store.search();
  expect(store.loading).toBe(true);
  expect(store.destinations).toEqual([]);
  resolve({
    budget_type: "airfare",
    destinations: [
      { id: 1, kind: "flight", price: 10000, currency: "TWD", status: "fits" },
    ],
    comparisons: [],
    demo: false,
    source: "round-trip-airfare",
  });
  await pending;
  expect(api.searchBudgetTrips.mock.calls[0][0].budget).toBe(30000);
  expect(api.searchBudgetTrips.mock.calls[0][0].days).toBe(5);
  expect(api.searchBudgetTrips.mock.calls[0][0].end).toBe("2099-12-05");
  expect(store.destinations[0].price).toBe(10000);
  expect(store.destinations[0].cost).toBeUndefined();
  expect(store.destinations[0].highlights).toHaveLength(3);
  expect(store.loading).toBe(false);
});
it("never silently falls back to budget matches when the backend fails", async () => {
  api.searchBudgetTrips.mockRejectedValue(Error("offline"));
  const store = useTravelStore();
  await store.initialize();
  await store.search();
  expect(store.error).toBe("offline");
  expect(store.destinations).toEqual([]);
});
it("keeps the editable budget draft and rejects invalid or blank amounts", async () => {
  const store = useTravelStore();
  for (const amount of ["", "oops", "-1", "2.5", "10000001"]) {
    store.form.budget = amount;
    await store.search();
    expect(store.error).toContain("預算");
    expect(store.form.budget).toBe(amount);
  }
  expect(api.searchBudgetTrips).not.toHaveBeenCalled();
});
it("fills late destinations through status polling without searching again", async () => {
  vi.useFakeTimers();
  api.searchBudgetTrips.mockResolvedValue({
    destinations: [{ id: 1, price: 20000, status: "fits" }],
    comparisons: [{ id: 2, status: "pending_flight" }],
    search_id: "ongoing",
    pending_count: 1,
  });
  api.getBudgetProgress.mockResolvedValue({
    destinations: [
      { id: 1, price: 20000, status: "fits" },
      { id: 2, price: 25000, status: "fits" },
    ],
    comparisons: [{ id: 2, status: "fits" }],
    search_id: "ongoing",
    pending_count: 0,
  });
  const store = useTravelStore();
  await store.search();
  expect(store.destinations).toHaveLength(0);
  expect(store.refreshingResults).toBe(true);
  await vi.advanceTimersByTimeAsync(1500);
  expect(store.destinations).toHaveLength(2);
  expect(store.refreshingResults).toBe(false);
  expect(api.searchBudgetTrips).toHaveBeenCalledTimes(1);
  expect(api.getBudgetProgress).toHaveBeenCalledTimes(1);
});
it("never publishes terminal partial results as a successful search", async () => {
  api.searchBudgetTrips.mockResolvedValue({
    destinations: [{ id: 1, price: 8000 }],
    comparisons: [],
    partial: true,
    pending_count: 0,
  });
  const store = useTravelStore();
  await store.search();
  expect(store.destinations).toEqual([]);
  expect(store.error).toContain("查詢失敗");
  expect(store.searchMeta).toBeNull();
  expect(store.refreshingResults).toBe(false);
});
it("does not reveal buffered cards when a background route fails", async () => {
  vi.useFakeTimers();
  api.searchBudgetTrips.mockResolvedValue({
    destinations: [{ id: 1, price: 8000 }],
    comparisons: [],
    search_id: "failed-route",
    pending_count: 1,
    partial: true,
  });
  api.getBudgetProgress.mockResolvedValue({
    destinations: [{ id: 1, price: 8000 }],
    comparisons: [],
    pending_count: 0,
    partial: true,
  });
  const store = useTravelStore();
  await store.search();
  expect(store.destinations).toEqual([]);
  expect(store.refreshingResults).toBe(true);
  await vi.advanceTimersByTimeAsync(1500);
  expect(store.destinations).toEqual([]);
  expect(store.error).toContain("查詢失敗");
  expect(store.refreshingResults).toBe(false);
});
it("commits a completed status even when the comparison rows did not change", async () => {
  vi.useFakeTimers();
  const rows = [{ id: 1, status: "fits" }];
  api.searchBudgetTrips.mockResolvedValue({
    destinations: [],
    comparisons: rows,
    search_id: "same-rows",
    pending_count: 1,
    partial: true,
  });
  api.getBudgetProgress.mockResolvedValue({
    destinations: [{ id: 1, price: 8000 }],
    comparisons: rows,
    pending_count: 0,
    partial: false,
  });
  const store = useTravelStore();
  await store.search();
  expect(store.destinations).toEqual([]);
  await vi.advanceTimersByTimeAsync(1500);
  expect(store.destinations.map((d) => d.id)).toEqual([1]);
  expect(store.refreshingResults).toBe(false);
});
it("keeps skeleton state during status errors and never reveals buffered results on timeout", async () => {
  vi.useFakeTimers();
  api.searchBudgetTrips.mockResolvedValue({
    destinations: [{ id: 1, price: 8000 }],
    comparisons: [],
    search_id: "timeout",
    pending_count: 1,
    partial: true,
  });
  api.getBudgetProgress.mockRejectedValue(Error("offline"));
  const store = useTravelStore();
  await store.search();
  await vi.advanceTimersByTimeAsync(59999);
  expect(store.refreshingResults).toBe(true);
  expect(store.destinations).toEqual([]);
  await vi.advanceTimersByTimeAsync(1);
  expect(store.refreshingResults).toBe(false);
  expect(store.destinations).toEqual([]);
  expect(store.searchMeta).toBeNull();
  expect(store.error).toContain("逾時");
});
it("ignores completion from a previous search after the user changes conditions", async () => {
  vi.useFakeTimers();
  let finish;
  api.searchBudgetTrips
    .mockResolvedValueOnce({
      destinations: [],
      comparisons: [],
      search_id: "old",
      pending_count: 1,
    })
    .mockResolvedValueOnce({
      destinations: [{ id: 2, price: 25000, status: "fits" }],
      comparisons: [{ id: 2, status: "fits" }],
      search_id: "new",
      pending_count: 0,
    });
  api.getBudgetProgress.mockReturnValue(
    new Promise((resolve) => {
      finish = resolve;
    }),
  );
  const store = useTravelStore();
  await store.search();
  vi.advanceTimersByTime(1500);
  await Promise.resolve();
  store.form.country = "韓國";
  await store.search();
  finish({
    destinations: [{ id: 1, price: 10000, status: "fits" }],
    comparisons: [{ id: 1, status: "fits" }],
    pending_count: 0,
  });
  await Promise.resolve();
  await Promise.resolve();
  expect(store.destinations.map((d) => d.id)).toEqual([2]);
  expect(store.searchMeta.search_id).toBe("new");
});
