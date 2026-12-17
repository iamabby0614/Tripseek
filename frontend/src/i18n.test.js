import { afterEach, describe, expect, it, vi } from "vitest";
import { createSSRApp } from "vue";
import { renderToString } from "@vue/server-renderer";
import { createPinia } from "pinia";
import { createMemoryHistory, createRouter } from "vue-router";
import { english, i18n, setLanguage, translate } from "./i18n";
import HomePage from "./views/HomePage.vue";
import GuidesPage from "./views/GuidesPage.vue";
import FavoritesPage from "./views/FavoritesPage.vue";
import TripDetail from "./views/TripDetail.vue";
import { useTravelStore } from "./stores/travel";
import { useGuidesStore } from "./stores/guides";
import { askAssistant } from "./services/travel";
import { demoSearch } from "./services/demoFallback";
import { recommendDestinations } from "./services/recommendations";

afterEach(() => {
  setLanguage("zh-TW");
  vi.unstubAllGlobals();
});

function seedTrips(store) {
  const result = recommendDestinations(store.form);
  store.destinations = result.destinations;
  store.searchMeta = result;
}

async function render(component, pinia = createPinia()) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: "/", component }],
  });
  await router.push("/");
  return renderToString(
    createSSRApp(component).use(pinia).use(i18n).use(router),
  );
}

describe("Chinese and English", () => {
  it("does not restore retired total-budget summaries or produce NaN with airfare-only counts", async () => {
    const pinia = createPinia(),
      store = useTravelStore(pinia);
    const result = demoSearch({ ...store.form, country: "", budget: 100000 });
    store.destinations = result.destinations;
    store.searchMeta = {
      ...result,
      notice: "",
      counts: {
        fits: 8,
        over_budget: 2,
        no_flight: 0,
        pending_flight: 0,
        unavailable: 0,
      },
    };
    const html = await render(HomePage, pinia);
    expect(html).toContain("適合你預算的國家");
    expect(html).toContain("每人來回機票預算（NT$）");
    for (const text of [
      "NaN",
      "已確認符合預算的目的地",
      "超出預算",
      "尚待確認",
      "未查到可用航班",
      "暫時查詢失敗",
      "按下搜尋後",
      "每人整趟預算",
      "旅行主題",
      "搜尋中…",
    ])
      expect(html).not.toContain(text);
    expect(html).toContain("◀");
    expect(html).toContain("▶");
  });
  it("clearly labels demo prices and does not present them as real provider quotes", async () => {
    const pinia = createPinia(),
      store = useTravelStore(pinia);
    store.form.country = "日本";
    store.form.budget = 20000;
    const result = demoSearch(store.form);
    store.destinations = result.destinations;
    store.searchMeta = result;
    const html = await render(HomePage, pinia);
    expect(html).toContain("展示模式");
    expect(html).toContain("來回機票展示價");
    expect(html).not.toContain("來回機票參考價");
    expect(html).toContain("NT$ 9,800");
    setLanguage("en");
    const english = await render(HomePage, pinia);
    expect(english).toContain("Example round-trip airfare");
    expect(english).toContain("Demo mode");
  });
  it("keeps only skeletons until all background results finish, then reveals cards and pagination together", async () => {
    const pinia = createPinia(),
      store = useTravelStore(pinia);
    seedTrips(store);
    store.searchMeta = { ...store.searchMeta, notice: "partial search notice" };
    store.refreshingResults = true;
    const pending = await render(HomePage, pinia);
    expect(
      (pending.match(/data-testid="destination-skeleton"/g) || []).length,
    ).toBe(4);
    expect(pending).toContain('aria-busy="true"');
    expect(pending).not.toContain("探索景點與攻略");
    expect(pending).not.toContain("目的地分頁");
    expect(pending).not.toContain("partial search notice");
    store.refreshingResults = false;
    const completed = await render(HomePage, pinia);
    expect(completed).not.toContain('data-testid="destination-skeleton"');
    expect(completed).toContain("探索景點與攻略");
    expect(completed).toContain("目的地分頁");
    expect(completed).toContain('aria-busy="false"');
  });
  it("translates all registered phrases and preserves Chinese by default", () => {
    expect(translate("尋找目的地")).toBe("尋找目的地");
    setLanguage("en");
    for (const [key, value] of Object.entries(english))
      expect(translate(key)).toBe(value);
  });

  it("persists the preference, updates HTML language and ignores unknown locales", () => {
    const setItem = vi.fn(),
      document = { documentElement: { lang: "" } };
    vi.stubGlobal("localStorage", { setItem });
    vi.stubGlobal("document", document);
    setLanguage("en");
    expect(setItem).toHaveBeenLastCalledWith("tripseek-locale", "en");
    expect(document.documentElement.lang).toBe("en");
    setLanguage("fr");
    expect(i18n.global.locale.value).toBe("en");
  });

  it("renders translated search options without changing server identifiers", async () => {
    const pinia = createPinia(),
      store = useTravelStore(pinia);
    store.form.country = "日本";
    setLanguage("en");
    const html = await render(HomePage, pinia);
    expect(html).toContain("Find destinations");
    expect(html).toContain("Taipei (TPE)");
    expect(html).toMatch(/value="日本"[^>]*>\s*Japan/);
    expect(html).toContain('value="台北 (TPE)"');
    expect(html).toContain("Return date");
    expect(html).toContain("Round-trip airfare budget per person (TWD)");
    expect(html).not.toContain("Full-trip budget per person");
    expect(html).not.toContain("Trip length (days)");
    expect(store.form.country).toBe("日本");
    expect(store.form.origin).toBe("台北 (TPE)");
    setLanguage("zh-TW");
    expect(await render(HomePage, pinia)).toContain("尋找目的地");
  });

  it("renders guide and favorite pages in English", async () => {
    setLanguage("en");
    expect(await render(GuidesPage)).toContain("Create my AI travel guide");
    expect(await render(FavoritesPage)).toContain("My saved trips");
  });

  it("shows editorial destination content without fares or Google Flights links", async () => {
    const pinia = createPinia(),
      store = useTravelStore(pinia);
    store.form.country = "日本";
    seedTrips(store);
    const html = await render(HomePage, pinia);
    expect(html).toContain("景點靈感");
    expect(html).toContain("大阪城公園");
    expect(html).not.toContain("機票價格比較");
    expect(html).not.toContain("各國旅費比較");
    expect(html).not.toContain("預算分配建議");
    expect(html).not.toContain("整趟旅費分配圓環圖");
    expect(html).not.toContain("<table");
    expect(html).not.toContain("Google Flights");
    expect(html).not.toContain("查看航班");
    expect(html).not.toContain("尚未查詢機票");
    expect(html).not.toContain("查詢這個國家的機票");
    expect(html).not.toContain('data-testid="flight-reference-price"');
    expect(html).not.toContain("30 國名單與排名來源");
    expect(html).not.toContain("找到預算內的下一趟旅行");
    expect(html).not.toContain("先看看景點靈感");
    setLanguage("en");
    const english = await render(HomePage, pinia);
    expect(english).toContain("Osaka Castle Park");
    expect(english).toContain("Explore places &amp; guides");
  });

  it("shows only the round-trip airfare rather than total or local travel spending", async () => {
    const pinia = createPinia(),
      store = useTravelStore(pinia);
    store.form.country = "日本";
    store.form.budget = 50000;
    seedTrips(store);
    store.destinations[0].cost = {
      flight: 8000,
      local_total: 22000,
      total: 30000,
    };
    const html = await render(HomePage, pinia);
    expect(html).toContain("來回機票參考價");
    expect(html).not.toContain("NT$ 30,000");
    expect(html).toContain("NT$ 8,000");
    expect(html).not.toContain("NT$ 22,000");
    expect(html).not.toContain("住宿、餐飲、交通與景點娛樂");
    expect(html).not.toContain("尚未查詢機票");
    setLanguage("en");
    const translated = await render(HomePage, pinia);
    expect(translated).toContain("Round-trip airfare reference price");
    expect(translated).toContain("Per person · Round trip");
  });

  it("shows six attraction cards with only the top three photo badges", async () => {
    const pinia = createPinia(),
      store = useTravelStore(pinia);
    const fetch = vi.fn();
    vi.stubGlobal("fetch", fetch);
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [{ path: "/trip/:id", component: TripDetail }],
    });
    await router.push("/trip/1");
    const html = await renderToString(
      createSSRApp(TripDetail).use(pinia).use(i18n).use(router),
    );
    expect(html).toContain("大阪城公園");
    expect(html).not.toContain("預算分配建議");
    expect(html).toContain("六個精選景點");
    expect(html).toContain("海遊館");
    expect((html.match(/loading="lazy"/g) || []).length).toBe(7);
    expect((html.match(/data-testid="attraction-card"/g) || []).length).toBe(6);
    const badges = [
      ...html.matchAll(/data-testid="attraction-rank"[^>]*>(.*?)<\/span>/g),
    ];
    expect(badges.map((match) => match[1].trim())).toEqual(["1", "2", "3"]);
    expect(html).not.toContain("建議停留");
    expect(html).not.toContain("交通方式");
    expect(html).not.toContain("推薦玩法");
    expect(html).not.toContain("參觀準備");
    expect(html).not.toContain("地圖與交通");
    expect(html).not.toContain("查看景點資訊");
    expect(html).not.toContain('target="_blank"');
    expect(html).not.toContain("lg:grid-cols-4");
    expect(html).not.toContain("圖片授權資訊");
    expect(html).not.toContain("照片來源");
    expect(html).not.toContain("整趟旅費分配圓環圖");
    expect(html).not.toContain("分析旅費");
    expect(html).not.toContain("2026-12-20 → 2026-12-24");
    expect(html).not.toContain("從景點開始，找到旅行靈感");
    expect(html).not.toContain("依景點代表性與旅行主題整理");
    expect(html).not.toContain("各國旅費比較");
    expect(html).not.toContain("預算分析目的地");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("passes the selected locale to chat and guide requests", async () => {
    const fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ answer: "Travel advice", demo: false }),
    });
    vi.stubGlobal("fetch", fetch);
    setLanguage("en");
    await askAssistant("Plan a trip", null);
    expect(JSON.parse(fetch.mock.calls[0][1].body).locale).toBe("en");
    const guide = useGuidesStore(createPinia());
    await guide.generate();
    expect(JSON.parse(fetch.mock.calls[1][1].body).locale).toBe("en");
    expect(guide.result.answer).toBe("Travel advice");
    const calls = fetch.mock.calls.length;
    setLanguage("zh-TW");
    expect(fetch).toHaveBeenCalledTimes(calls);
    expect(guide.result.answer).toBe("Travel advice");
  });
});
