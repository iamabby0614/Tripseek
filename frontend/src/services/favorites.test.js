import { afterEach, beforeEach, expect, it, vi } from "vitest";
import {
  addFavorite,
  removeFavorite,
  getFavorites,
  cachedFavorites,
  favoriteStorageMode,
} from "./favorites";

const key = "tripseek-favorites-v1";
const trip = {
  id: 1,
  city: "大阪",
  country: "日本",
  price: 6000,
  currency: "TWD",
  days: 5,
  date: "2099-12-01 → 2099-12-05",
  segments: [],
};
let storage;
const response = (data, status = 200) => ({
  ok: status < 400,
  status,
  json: async () => data,
});
beforeEach(() => {
  storage = new Map();
  vi.stubGlobal("localStorage", {
    getItem: (k) => storage.get(k) ?? null,
    setItem: (k, v) => storage.set(k, v),
  });
  favoriteStorageMode.value = "backend";
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

it("keeps demonstration favorites locally without uploading sample fares", async () => {
  const fetch = vi.fn().mockResolvedValue(response({ favorites: [] }));
  vi.stubGlobal("fetch", fetch);
  const demo = {
    ...trip,
    kind: "destination",
    is_demo: true,
    source: "demo-catalog",
  };
  await addFavorite(1, undefined, demo);
  expect(fetch).not.toHaveBeenCalled();
  expect(JSON.parse(storage.get(key)).pending).toEqual({});
  expect((await getFavorites())[0]).toMatchObject({
    is_demo: true,
    source: "demo-catalog",
  });
  expect(fetch).toHaveBeenCalledTimes(1);
  await removeFavorite(1);
  expect(cachedFavorites()).toEqual([]);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("saves and reads a full favorite locally when the backend is offline", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")));
  await addFavorite(1, "search-id", trip);
  expect(cachedFavorites()[0]).toMatchObject({ ...trip, saved_locally: true });
  expect((await getFavorites())[0].price).toBe(6000);
  expect(favoriteStorageMode.value).toBe("local");
  expect(JSON.parse(storage.get(key)).pending["1"].action).toBe("add");
});

it("falls back when Flask is running but the database returns 503", async () => {
  storage.set(key, JSON.stringify({ version: 1, items: [trip], pending: {} }));
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(response({ error: "database unavailable" }, 503)),
  );
  expect(await getFavorites()).toEqual([trip]);
  expect(favoriteStorageMode.value).toBe("local");
});

it("merges local additions into the backend after recovery without calling flight or AI APIs", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")));
  await addFavorite(1, "expired-search", trip);
  const other = { ...trip, id: 2, city: "首爾" };
  const fetch = vi.fn(async (url, options) => {
    if (options.method === "POST")
      return response({
        status: "saved",
        favorite: {
          ...JSON.parse(options.body).trip,
          source: "browser-favorite",
        },
      });
    return response({ favorites: [other] });
  });
  vi.stubGlobal("fetch", fetch);
  expect((await getFavorites()).map((item) => item.id)).toEqual([2, 1]);
  expect(fetch.mock.calls.map((call) => call[0])).toEqual([
    "/api/favorites",
    "/api/favorites/import",
  ]);
  expect(JSON.parse(storage.get(key)).pending).toEqual({});
  expect(favoriteStorageMode.value).toBe("backend");
});

it("removes local favorites and replays deletion instead of resurrecting them", async () => {
  storage.set(key, JSON.stringify({ version: 1, items: [trip], pending: {} }));
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")));
  await removeFavorite(1);
  expect(cachedFavorites()).toEqual([]);
  const fetch = vi.fn(async (url, options) =>
    response(
      options.method === "DELETE"
        ? { status: "removed" }
        : { favorites: [trip] },
    ),
  );
  vi.stubGlobal("fetch", fetch);
  expect(await getFavorites()).toEqual([]);
  expect(fetch.mock.calls[1][0]).toBe("/api/favorites/1");
  expect(JSON.parse(storage.get(key)).pending).toEqual({});
});

it("retains pending changes when synchronization fails part way through", async () => {
  storage.set(
    key,
    JSON.stringify({
      version: 1,
      items: [trip],
      pending: { 1: { action: "add" } },
    }),
  );
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValueOnce(response({ favorites: [] }))
      .mockRejectedValueOnce(new TypeError("offline")),
  );
  expect((await getFavorites())[0].id).toBe(1);
  expect(JSON.parse(storage.get(key)).pending["1"].action).toBe("add");
});

it("uses the backend normally and saves a browser backup", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(response({ favorites: [trip] })),
  );
  expect(await getFavorites()).toEqual([trip]);
  expect(cachedFavorites()).toEqual([trip]);
  expect(favoriteStorageMode.value).toBe("backend");
});
it("returns the saved server snapshot without requesting the whole list", async () => {
  const destination = { ...trip, kind: "destination" },
    saved = { ...destination, source: "editorial-catalog" };
  const fetch = vi
    .fn()
    .mockResolvedValue(response({ status: "saved", favorite: saved }));
  vi.stubGlobal("fetch", fetch);
  expect(await addFavorite(1, "search", destination)).toEqual(saved);
  expect(cachedFavorites()).toEqual([saved]);
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(fetch.mock.calls[0][0]).toBe("/api/favorites/import");
});
it("preserves a priced flight favorite through the server-owned search snapshot", async () => {
  const priced = { ...trip, kind: "flight" };
  const fetch = vi.fn().mockResolvedValue(response({ status: "saved" }));
  vi.stubGlobal("fetch", fetch);
  expect(await addFavorite(1, "airfare-search", priced)).toEqual(priced);
  expect(fetch.mock.calls[0][0]).toBe("/api/favorites");
  expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({
    destination_id: 1,
    search_id: "airfare-search",
  });
  expect(cachedFavorites()[0].price).toBe(6000);
});
it("avoids repeated failing requests while saving subsequent local changes", async () => {
  const fetch = vi.fn().mockRejectedValue(new TypeError("offline"));
  vi.stubGlobal("fetch", fetch);
  await addFavorite(1, "search", trip);
  await addFavorite(2, "search", { ...trip, id: 2, city: "首爾" });
  await removeFavorite(1);
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(cachedFavorites().map((item) => item.id)).toEqual([2]);
  expect(JSON.parse(storage.get(key)).pending).toEqual({
    1: { action: "remove" },
    2: { action: "add" },
  });
});

it("does not claim success if browser storage cannot persist the offline favorite", async () => {
  vi.stubGlobal("localStorage", {
    getItem: () => null,
    setItem: () => {
      throw Error("quota exceeded");
    },
  });
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")));
  await expect(addFavorite(1, "search", trip)).rejects.toThrow(
    "瀏覽器無法儲存收藏",
  );
});

it("does not hide authorization errors behind a local save", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(response({ error: "forbidden" }, 403)),
  );
  await expect(addFavorite(1, "search", trip)).rejects.toThrow("forbidden");
  expect(cachedFavorites()).toEqual([]);
});

it("recovers from a hanging server within the bounded timeout", async () => {
  vi.useFakeTimers();
  vi.stubGlobal(
    "fetch",
    vi.fn(
      (url, options) =>
        new Promise((resolve, reject) =>
          options.signal.addEventListener("abort", () =>
            reject(new DOMException("timeout", "AbortError")),
          ),
        ),
    ),
  );
  const pending = getFavorites();
  await vi.advanceTimersByTimeAsync(3500);
  expect(await pending).toEqual([]);
  expect(favoriteStorageMode.value).toBe("local");
});
it("purges expired local favorites and pending uploads while offline", async () => {
  const expired = { ...trip, id: 2, date: "2000-01-01 → 2000-01-05" };
  storage.set(
    key,
    JSON.stringify({
      version: 1,
      items: [expired, trip],
      pending: { 2: { action: "add" } },
    }),
  );
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")));
  expect(cachedFavorites()).toEqual([trip]);
  expect(await getFavorites()).toEqual([trip]);
  expect(JSON.parse(storage.get(key)).pending).toEqual({});
  await expect(addFavorite(2, "old", expired)).rejects.toThrow("旅遊日期已過");
});
it("does not delete a new valid server favorite when the old local snapshot expired", async () => {
  storage.set(
    key,
    JSON.stringify({
      version: 1,
      items: [{ ...trip, date: "2000-01-01 → 2000-01-05" }],
      pending: { 1: { action: "add" } },
    }),
  );
  const fetch = vi.fn().mockResolvedValue(response({ favorites: [trip] }));
  vi.stubGlobal("fetch", fetch);
  expect(await getFavorites()).toEqual([trip]);
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(JSON.parse(storage.get(key)).pending).toEqual({});
});
