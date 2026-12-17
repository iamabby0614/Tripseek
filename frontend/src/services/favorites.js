import { ref } from "vue";
import { favoriteExpired } from "./favoriteExpiry";
import { demoOnly } from "./demoFallback";

export const favoriteStorageMode = ref("backend");
const KEY = "tripseek-favorites-v1";
const demoItem = (item) =>
  item?.is_demo === true && item?.source === "demo-catalog";
let queue = Promise.resolve();
let retryAfter = 0;
const serialize = (work) => {
  const task = queue.then(work, work);
  queue = task.catch(() => {});
  return task;
};
function read() {
  const raw = localStorage.getItem(KEY);
  if (!raw) return { version: 1, items: [], pending: {} };
  const state = JSON.parse(raw);
  if (
    state.version !== 1 ||
    !Array.isArray(state.items) ||
    !state.pending ||
    typeof state.pending !== "object" ||
    Array.isArray(state.pending)
  )
    throw Error("本機收藏資料無法讀取，請勿清除瀏覽器資料。");
  const expired = state.items.filter((item) => favoriteExpired(item));
  if (expired.length) {
    state.items = state.items.filter((item) => !favoriteExpired(item));
    for (const item of expired) {
      if (state.pending[item.id]?.action === "add")
        delete state.pending[item.id];
    }
    write(state);
  }
  return state;
}
function write(state) {
  try {
    localStorage.setItem(KEY, JSON.stringify(state));
  } catch {
    throw Error("瀏覽器無法儲存收藏，請檢查儲存空間與隱私設定。");
  }
}
function mirror(state) {
  try {
    write(state);
  } catch {
    // The backend copy has already been saved; the local mirror is optional.
  }
}
export function cachedFavorites() {
  try {
    return read().items;
  } catch {
    return [];
  }
}
async function request(path = "", options = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 3500);
  try {
    const response = await fetch(`/api/favorites${path}`, {
      ...options,
      headers: { "Content-Type": "application/json" },
      signal: controller.signal,
    });
    let data;
    try {
      data = await response.json();
    } catch {
      throw Object.assign(Error("收藏服務暫時無法連線。"), {
        unavailable: true,
      });
    }
    if (!response.ok)
      throw Object.assign(Error(data.error || "收藏服務暫時無法連線。"), {
        unavailable: response.status >= 500 || response.status === 404,
        status: response.status,
      });
    return data;
  } catch (error) {
    if (error.name === "AbortError" || error instanceof TypeError)
      error.unavailable = true;
    throw error;
  } finally {
    clearTimeout(timer);
  }
}
function offline() {
  retryAfter = Date.now() + 15000;
  favoriteStorageMode.value = "local";
}
function localState() {
  try {
    return read();
  } catch (error) {
    if (error instanceof SyntaxError)
      throw Error("本機收藏資料無法讀取，請勿清除瀏覽器資料。");
    throw error;
  }
}
async function load() {
  let state;
  try {
    state = localState();
  } catch (error) {
    if (demoOnly()) throw error;
    const data = await request();
    if (!Array.isArray(data.favorites)) throw error;
    favoriteStorageMode.value = "backend";
    return data.favorites.filter((item) => !favoriteExpired(item));
  }
  try {
    if (demoOnly()) {
      favoriteStorageMode.value = "local";
      return state.items;
    }
    const data = await request();
    if (!Array.isArray(data.favorites))
      throw Object.assign(Error("收藏資料不完整。"), { unavailable: true });
    const remote = new Map(data.favorites.map((item) => [item.id, item]));
    for (const item of data.favorites) {
      if (favoriteExpired(item)) {
        await request(`/${item.id}`, { method: "DELETE" });
        remote.delete(item.id);
      }
    }
    for (const [id, change] of Object.entries(state.pending)) {
      if (change.action === "remove") {
        await request(`/${Number(id)}`, { method: "DELETE" });
        remote.delete(Number(id));
      } else {
        const item = state.items.find((item) => item.id === Number(id));
        if (!item) throw Error("本機收藏資料無法讀取，請勿清除瀏覽器資料。");
        if (demoItem(item)) {
          delete state.pending[id];
          mirror(state);
          continue;
        }
        const imported = await request("/import", {
          method: "POST",
          body: JSON.stringify({ trip: item }),
        });
        remote.set(item.id, imported.favorite);
      }
      delete state.pending[id];
      mirror(state);
    }
    for (const item of state.items)
      if (demoItem(item) && !remote.has(item.id)) remote.set(item.id, item);
    state.items = [...remote.values()];
    favoriteStorageMode.value = "backend";
    mirror(state);
    return state.items;
  } catch (error) {
    if (!error.unavailable) throw error;
    offline();
    return state.items;
  }
}
export const getFavorites = () => serialize(load);
export const addFavorite = (id, searchId, trip) =>
  serialize(async () => {
    if (favoriteExpired(trip)) throw Error("旅遊日期已過，無法加入收藏。");
    if (demoOnly() || demoItem(trip)) {
      const state = localState(),
        item = { ...trip, saved_locally: true };
      state.items = [...state.items.filter((row) => row.id !== id), item];
      delete state.pending[id];
      write(state);
      return item;
    }
    try {
      if (favoriteStorageMode.value === "local" && Date.now() < retryAfter)
        throw Object.assign(Error("收藏服務暫時無法連線。"), {
          unavailable: true,
        });
      const data =
        trip?.kind === "destination"
          ? await request("/import", {
              method: "POST",
              body: JSON.stringify({ trip }),
            })
          : await request("", {
              method: "POST",
              body: JSON.stringify({ destination_id: id, search_id: searchId }),
            });
      const item = data.favorite || trip;
      favoriteStorageMode.value = "backend";
      if (item) {
        try {
          const state = read();
          state.items = [...state.items.filter((row) => row.id !== id), item];
          delete state.pending[id];
          mirror(state);
        } catch {}
      }
      return item;
    } catch (error) {
      if (!error.unavailable) throw error;
      if (!trip || trip.id !== id)
        throw Error("缺少可儲存的旅程資料，請重新搜尋。");
      const state = localState();
      const item = { ...trip, saved_locally: true };
      state.items = [...state.items.filter((row) => row.id !== id), item];
      state.pending[id] = { action: "add" };
      write(state);
      offline();
      return item;
    }
  });
export const removeFavorite = (id) =>
  serialize(async () => {
    if (
      demoOnly() ||
      cachedFavorites().some((item) => item.id === id && demoItem(item))
    ) {
      const state = localState();
      state.items = state.items.filter((item) => item.id !== id);
      delete state.pending[id];
      write(state);
      return;
    }
    try {
      if (favoriteStorageMode.value === "local" && Date.now() < retryAfter)
        throw Object.assign(Error("收藏服務暫時無法連線。"), {
          unavailable: true,
        });
      await request(`/${id}`, { method: "DELETE" });
      favoriteStorageMode.value = "backend";
      try {
        const state = read();
        state.items = state.items.filter((item) => item.id !== id);
        delete state.pending[id];
        mirror(state);
      } catch {}
    } catch (error) {
      if (!error.unavailable) throw error;
      const state = localState();
      state.items = state.items.filter((item) => item.id !== id);
      state.pending[id] = { action: "remove" };
      write(state);
      offline();
    }
  });
