import { computed, onScopeDispose, reactive, ref, watch } from "vue";
import { defineStore } from "pinia";
import {
  getFavorites,
  addFavorite,
  removeFavorite,
  askAssistant,
  searchBudgetTrips,
  getBudgetProgress,
} from "../services/travel";
import {
  recommendedCatalog as catalog,
  refreshCatalog,
  popularitySource,
} from "../services/destinationCatalog";
import { cachedFavorites, favoriteStorageMode } from "../services/favorites";
import { favoriteExpired } from "../services/favoriteExpiry";
import { recommendDestinations } from "../services/recommendations";
import { daysBetween } from "../services/tripDates";

export const useTravelStore = defineStore("travel", () => {
  const localDate = (date) =>
    [
      date.getFullYear(),
      String(date.getMonth() + 1).padStart(2, "0"),
      String(date.getDate()).padStart(2, "0"),
    ].join("-");
  const now = new Date();
  const today = localDate(now);
  const returnDay = new Date(now);
  returnDay.setDate(returnDay.getDate() + 5);
  const form = reactive({
    origin: "台北 (TPE)",
    start: today,
    end: localDate(returnDay),
    budget: 20000,
    country: "",
    days: 6,
  });
  const searchMeta = ref(null),
    hasSearched = ref(false);
  const destinations = ref([]),
    saved = ref([]),
    loading = ref(false),
    booting = ref(false),
    chatting = ref(false);
  const pendingFavoriteIds = reactive(new Set());
  const busyFavorite = computed(
    () => pendingFavoriteIds.values().next().value ?? null,
  );
  const toast = ref(""),
    error = ref(""),
    question = ref(""),
    chatError = ref("");
  let favoriteLoad,
    favoriteRevision = 0;
  const favoriteVersions = new Map();
  const messages = ref([]);
  const favoritesError = ref("");
  const page = ref(1),
    pageSize = 4;
  const countries = computed(() => [
    ...new Set(catalog.map((d) => d.country)),
    "非洲",
  ]);
  watch(
    () => popularitySource.year,
    () => {
      if (form.country && !countries.value.includes(form.country))
        form.country = "";
    },
    { flush: "post" },
  );
  const pageCount = computed(() =>
    Math.max(1, Math.ceil(destinations.value.length / pageSize)),
  );
  const visibleDestinations = computed(() =>
    destinations.value.slice(
      (page.value - 1) * pageSize,
      page.value * pageSize,
    ),
  );
  const favoriteIds = computed(() => new Set(saved.value.map((d) => d.id)));
  let timer,
    initializing,
    initialized = false;
  let refreshTimer,
    refreshController,
    searchSequence = 0;
  const refreshingResults = ref(false);
  function stopRefresh() {
    clearTimeout(refreshTimer);
    refreshController?.abort();
    refreshingResults.value = false;
  }
  function decorate(result, editorial) {
    const byId = new Map(editorial.destinations.map((d) => [d.id, d]));
    return {
      ...result,
      destinations: result.recommendation_source === 'openrouter'
        ? result.destinations.map((d) => ({ ...byId.get(d.id), ...d }))
        : result.destinations.map((d) => ({ ...byId.get(d.id), ...d }))
            .sort((a, b) => a.price - b.price || a.id - b.id),
    };
  }
  function failSearch(message) {
    stopRefresh();
    destinations.value = [];
    searchMeta.value = null;
    page.value = 1;
    error.value = message;
  }
  function publishCompleted(result, snapshot) {
    if (
      result.pending_count ||
      result.partial ||
      ["running", "failed"].includes(result.search_status)
    )
      throw Error(result.notice || "部分目的地查詢失敗，請重新搜尋。");
    commitResult(result, snapshot);
  }
  function followProgress(snapshot, editorial, version, attempt = 0) {
    if (version !== searchSequence) return;
    if (!searchMeta.value?.search_id) {
      failSearch("查詢狀態不完整，請重新搜尋。");
      return;
    }
    refreshingResults.value = true;
    refreshTimer = setTimeout(async () => {
      if (version !== searchSequence) return;
      refreshController = new AbortController();
      try {
        const update = await getBudgetProgress(
          searchMeta.value.search_id,
          snapshot.budget,
          { signal: refreshController.signal },
        );
        if (version !== searchSequence) return;
        searchMeta.value = update;
        if (!update.pending_count) {
          refreshingResults.value = false;
          try {
            publishCompleted(decorate(update, editorial), snapshot);
          } catch (e) {
            failSearch(e.message);
          }
          return;
        }
      } catch {
        /* Keep skeletons while a temporary status request is unavailable. */
      }
      if (version !== searchSequence) return;
      if (searchMeta.value?.pending_count && attempt < 39)
        followProgress(snapshot, editorial, version, attempt + 1);
      else {
        failSearch("查詢逾時，請稍後重試。");
      }
    }, 1500);
  }
  watch(
    () => form.start,
    (start) => {
      if (start && form.end < start) form.end = start;
    },
  );
  function setPage(value) {
    page.value = Math.max(1, Math.min(pageCount.value, value));
  }
  function showToast(value) {
    toast.value = value;
    clearTimeout(timer);
    timer = setTimeout(() => {
      toast.value = "";
    }, 4000);
  }
  function commitResult(result, snapshot) {
    destinations.value = result.destinations;
    searchMeta.value = result;
    hasSearched.value = true;
    page.value = 1;
    try {
      sessionStorage.setItem("tripcat-form", JSON.stringify(snapshot));
      if (result.search_id)
        sessionStorage.setItem("meow-search-id", result.search_id);
    } catch {
      /* optional storage */
    }
  }
  async function search({ recommend = true } = {}) {
    if (loading.value || chatting.value) return;
    stopRefresh();
    const version = ++searchSequence;
    loading.value = true;
    error.value = "";
    destinations.value = [];
    searchMeta.value = null;
    hasSearched.value = false;
    page.value = 1;
    try {
      sessionStorage.removeItem("meow-search-id");
    } catch {
      /* optional storage */
    }
    try {
      const days = daysBetween(form.start, form.end);
      if (form.start < today) throw Error("出發日期不可早於今天。");
      const budget = Number(form.budget);
      if (
        !/^\d+$/.test(String(form.budget)) ||
        !Number.isSafeInteger(budget) ||
        budget < 1 ||
        budget > 10000000
      )
        throw Error("預算必須是 1 至 10,000,000 元的整數。");
      form.days = days;
      const snapshot = { ...form, budget, days };
      const editorial = recommendDestinations(snapshot);
      const result = decorate(await searchBudgetTrips(snapshot, { recommend }), editorial);
      if (result.pending_count) {
        searchMeta.value = result;
        followProgress(snapshot, editorial, version);
      } else publishCompleted(result, snapshot);
    } catch (e) {
      failSearch(e.message);
    } finally {
      loading.value = false;
    }
  }
  function loadFavorites() {
    if (favoriteLoad) return favoriteLoad;
    favoritesError.value = "";
    if (!saved.value.length && !pendingFavoriteIds.size)
      saved.value = cachedFavorites();
    const revision = favoriteRevision;
    favoriteLoad = (async () => {
      try {
        const items = await getFavorites();
        const merged = new Map(
          items
            .filter((item) => !favoriteExpired(item))
            .map((item) => [item.id, item]),
        );
        // A refresh started before a click must not undo that click on arrival.
        for (const [id, version] of favoriteVersions) {
          if (version > revision || pendingFavoriteIds.has(id)) {
            const current = saved.value.find((item) => item.id === id);
            if (current && !favoriteExpired(current)) merged.set(id, current);
            else merged.delete(id);
          }
        }
        saved.value = [...merged.values()];
      } catch (e) {
        favoritesError.value = e.message;
        throw e;
      }
    })().finally(() => {
      favoriteLoad = null;
    });
    return favoriteLoad;
  }
  function replaceFavorite(id, item, index = saved.value.length) {
    const items = saved.value.filter((row) => row.id !== id);
    if (item && !favoriteExpired(item))
      items.splice(Math.max(0, Math.min(index, items.length)), 0, item);
    saved.value = items;
  }
  async function toggleFavorite(d) {
    if (pendingFavoriteIds.has(d.id)) return;
    const index = saved.value.findIndex((item) => item.id === d.id);
    const previous = index >= 0 ? saved.value[index] : null;
    if (!previous && favoriteExpired(d)) {
      showToast("旅遊日期已過，無法加入收藏。");
      return;
    }
    pendingFavoriteIds.add(d.id);
    favoriteVersions.set(d.id, ++favoriteRevision);
    replaceFavorite(d.id, previous ? null : d);
    try {
      if (previous) await removeFavorite(d.id);
      else {
        const item = await addFavorite(d.id, searchMeta.value?.search_id, d);
        if (item)
          replaceFavorite(
            d.id,
            item,
            saved.value.findIndex((row) => row.id === d.id),
          );
      }
      favoritesError.value = "";
      showToast(`${d.city}${previous ? "已移除收藏" : "已加入收藏"}`);
    } catch (e) {
      replaceFavorite(d.id, previous, index >= 0 ? index : saved.value.length);
      showToast(e.message);
    } finally {
      favoriteVersions.set(d.id, ++favoriteRevision);
      pendingFavoriteIds.delete(d.id);
    }
  }
  function clearChat() {
    messages.value = [];
    chatError.value = "";
  }
  async function sendQuestion(text) {
    if (!text.trim() || chatting.value || loading.value) return;
    chatError.value = "";
    chatting.value = true;
    const content = text.trim(),
      history = messages.value
        .slice(-12)
        .map((m) => ({ role: m.role, content: m.content.slice(0, 4000) }));
    let answerMessage;
    messages.value.push({ role: "user", content });
    try {
      const result = await askAssistant(
        content,
        searchMeta.value?.search_id,
        history,
        (delta) => {
          if (!answerMessage) {
            messages.value.push({
              role: "assistant",
              content: "",
              sources: [],
              streaming: true,
            });
            answerMessage = messages.value[messages.value.length - 1];
          }
          answerMessage.content += delta;
        },
      );
      const completed = {
        role: "assistant",
        content: result.answer,
        sources: result.sources || [],
        demo: result.demo,
        officialOnly: !!result.official_only,
        streaming: false,
        incomplete: !!result.incomplete,
      };
      if (answerMessage) Object.assign(answerMessage, completed);
      else messages.value.push(completed);
      messages.value = messages.value.slice(-20);
    } catch (e) {
      chatError.value = e.message;
      if (answerMessage) {
        answerMessage.streaming = false;
        answerMessage.incomplete = true;
      } else messages.value.pop();
      question.value = content;
    } finally {
      chatting.value = false;
    }
  }
  async function askAI() {
    const text = question.value;
    question.value = "";
    await sendQuestion(text);
  }
  async function bootstrap() {
    booting.value = true;
    error.value = "";
    void loadFavorites().catch((e) => showToast(e.message));
    try {
      try {
        const previous = JSON.parse(
          sessionStorage.getItem("tripcat-form") || "null",
        );
        if (previous && typeof previous === "object")
          for (const k of ["origin", "budget", "country", "days"])
            if (k in previous) form[k] = previous[k];
        if (form.country && !countries.value.includes(form.country))
          form.country = "";
      } catch {
        /* storage unavailable or invalid */
      }
      initialized = true;
      void refreshCatalog();
    } catch (e) {
      error.value = e.message;
    } finally {
      booting.value = false;
    }
  }
  async function initialize(autoSearch = true) {
    if (!initialized) {
      if (!initializing)
        initializing = bootstrap().finally(() => {
          initializing = null;
        });
      await initializing;
    }
    // Apply each caller's search intent after the shared setup completes.
    if (autoSearch && initialized && !hasSearched.value) await search({ recommend:false });
  }
  let favoriteRetryTimer, favoriteExpiryTimer;
  function removeExpiredFavorites() {
    if (!saved.value.some((item) => favoriteExpired(item))) return;
    saved.value = saved.value.filter((item) => !favoriteExpired(item));
    void loadFavorites().catch(() => {});
  }
  function reconnectFavorites() {
    if (
      favoriteStorageMode.value === "local" &&
      busyFavorite.value === null &&
      document.visibilityState !== "hidden"
    )
      void loadFavorites().catch(() => {});
  }
  if (typeof window !== "undefined") {
    window.addEventListener("online", reconnectFavorites);
    favoriteRetryTimer = setInterval(reconnectFavorites, 15000);
    favoriteExpiryTimer = setInterval(removeExpiredFavorites, 60000);
    window.addEventListener("focus", removeExpiredFavorites);
  }
  onScopeDispose(() => {
    searchSequence++;
    stopRefresh();
    clearTimeout(timer);
    clearInterval(favoriteRetryTimer);
    clearInterval(favoriteExpiryTimer);
    if (typeof window !== "undefined")
      window.removeEventListener("focus", removeExpiredFavorites);
    if (typeof window !== "undefined")
      window.removeEventListener("online", reconnectFavorites);
  });
  return {
    form,
    today,
    searchMeta,
    hasSearched,
    refreshingResults,
    destinations,
    saved,
    loading,
    booting,
    chatting,
    pendingFavoriteIds,
    toast,
    error,
    question,
    messages,
    chatError,
    page,
    pageSize,
    countries,
    pageCount,
    visibleDestinations,
    favoriteIds,
    favoritesError,
    favoriteStorageMode,
    setPage,
    search,
    loadFavorites,
    toggleFavorite,
    sendQuestion,
    askAI,
    initialize,
    clearChat,
  };
});
