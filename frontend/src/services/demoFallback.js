// Authored examples for portfolio demos. These are not provider quotes or averages.
import { recommendDestinations } from "./recommendations";
import { allCatalog } from "./destinationCatalog";
import { destinationHighlights } from "./destinationHighlights";
import { translate } from "../i18n";

export const DEMO_NOTICE = "展示模式";
export const DEMO_SOURCE = "demo-catalog";
const fares = {
  1: 9800,
  2: 8500,
  3: 7800,
  4: 7200,
  5: 8800,
  6: 8200,
  7: 6800,
  8: 11500,
  9: 5200,
  10: 26000,
  11: 32000,
  12: 34000,
  13: 29000,
  14: 31000,
  15: 28000,
  16: 35000,
  17: 30000,
  18: 31000,
  19: 33000,
  20: 31000,
  21: 35000,
  22: 32000,
  23: 30000,
  24: 29000,
  25: 16000,
  26: 25000,
  27: 23000,
  28: 35000,
  29: 42000,
  30: 11000,
  31: 33000,
  32: 26000,
  33: 31000,
  34: 34000,
  35: 37000,
  36: 35000,
  37: 27000,
};
const cooldowns = {};
export const demoOnly = () =>
  import.meta.env.MODE === "demo" || import.meta.env.VITE_DATA_MODE === "demo";
export const useDemoNow = (kind) =>
  (import.meta.env.MODE === "hybrid" ? kind === "flights" : demoOnly()) ||
  Date.now() < (cooldowns[kind] || 0);
export function fallbackAllowed(error) {
  return !!(
    error?.unavailable ||
    error instanceof TypeError ||
    error?.name === "AbortError" ||
    [402, 404, 429, 502, 503, 504].includes(error?.status) ||
    /額度|使用上限|quota|credits|rate.limit|尚未.*設定|未正確設定|未設定.*key/i.test(
      error?.message || "",
    )
  );
}
export function pauseUnavailableService(kind) {
  cooldowns[kind] = Date.now() + 30000;
}
export function demoSearch(form) {
  const rows = recommendDestinations(form).destinations.map((d) => ({
    ...d,
    kind: "destination",
    price: fares[d.id] || 30000,
    currency: "TWD",
    is_demo: true,
    source: DEMO_SOURCE,
    status:
      (fares[d.id] || 30000) <= Number(form.budget) ? "fits" : "over_budget",
  }));
  return {
    budget_type: "airfare",
    destinations: rows
      .filter((d) => d.status === "fits")
      .sort((a, b) => a.price - b.price),
    comparisons: rows,
    counts: {
      fits: rows.filter((d) => d.status === "fits").length,
      over_budget: rows.filter((d) => d.status === "over_budget").length,
      no_flight: 0,
      unavailable: 0,
      pending_flight: 0,
    },
    demo: true,
    simulation: true,
    source: DEMO_SOURCE,
    partial: false,
    pending_count: 0,
    search_status: "complete",
    notice: DEMO_NOTICE,
  };
}
export function demoAnswer(question, locale = "zh-TW") {
  const en = locale === "en";
  const intro = en
    ? "Demo response: this is a prepared example, not a live AI answer."
    : "展示回覆：以下為預先準備的範例，非即時 AI 生成。";
  const selected = allCatalog.find((d) =>
    [d.country, d.city, translate(d.country), translate(d.city)].some(
      (name) => name && question.toLowerCase().includes(name.toLowerCase()),
    ),
  );
  let text;
  if (
    /安全|戰爭|簽證|疫情|天氣|safe|war\b|visa|weather|latest|最新|現在/i.test(
      question,
    )
  ) {
    text = en
      ? "Live safety, entry requirements and weather cannot be checked in demo mode. Check the relevant government and destination authorities before travelling."
      : "展示模式無法查核目前安全情勢、簽證、入境規定或天氣，請於出發前確認政府與當地主管機關的最新資訊。";
  } else if (selected) {
    const names = destinationHighlights(selected.id, locale)
      .places.slice(0, 3)
      .join(en ? ", " : "、");
    text = en
      ? `For ${translate(selected.country)} – ${translate(selected.city)}, start with ${names}. Group nearby sights into the same day and leave time for transport and rest. Explore the destination page for the full introductions. No current airfare or opening hours are confirmed here.`
      : `${selected.country} - ${selected.city}可以先從${names}開始規劃。同一天安排相近區域的景點，預留交通與休息時間；完整介紹可在目的地詳細頁瀏覽。此範例未查核即時票價與開放時間。`;
  } else if (/自然|nature|mountain/i.test(question)) {
    text = en
      ? "For nature-focused trips, consider New Zealand for mountains and lakes, Canada for forests and national parks, or Vietnam for coastal scenery. Compare driving requirements, season and trip length before choosing."
      : "喜歡自然景觀，可以考慮紐西蘭的山湖、加拿大的森林與國家公園，或越南的海岸景色。選擇前先比較是否需要自駕、旅行季節與可安排的天數。";
  } else if (/女生|女性|woman|women|female/i.test(question)) {
    text = en
      ? "For a first solo trip, compare Japan, Singapore and South Korea for public transport, accommodation location and communication. These are planning examples, not a current safety ranking. Choose well-connected accommodation and share your itinerary with someone you trust."
      : "第一次獨旅可先比較日本、新加坡與韓國的交通、住宿位置和溝通需求。這是規劃範例，不是即時安全排名；建議挑選交通方便的住宿，並把行程分享給信任的人。";
  } else {
    text = en
      ? "For a first independent trip, consider Osaka in Japan for convenient rail travel and food, Seoul in South Korea for city sightseeing, or Singapore for compact urban routes. This demo supports destination browsing, sample-airfare filtering and local favorites; it cannot answer arbitrary questions using a live model."
      : "第一次自由行可先考慮日本大阪：鐵路方便、美食選擇多；韓國首爾：適合城市景點與購物；或新加坡：適合安排集中的市區行程。展示版可體驗目的地瀏覽、範例票價篩選與本機收藏，無法使用即時模型回答所有自由提問。";
  }
  return {
    answer: `${intro}\n\n${text}`,
    demo: true,
    source: DEMO_SOURCE,
    sources: [],
    incomplete: false,
    llm: null,
  };
}
export function demoGuide(input) {
  const en = input.locale === "en";
  const destination = allCatalog.find((d) =>
    [d.country, d.city, translate(d.country), translate(d.city)].includes(
      input.country,
    ),
  );
  const places = destination
    ? destinationHighlights(destination.id, input.locale).places.slice(0, 6)
    : [];
  const title = en
    ? "Demo itinerary: a prepared template, not a live AI travel guide."
    : "展示攻略：以下為預設行程範本，非即時 AI 生成。";
  const text = en
    ? `${input.country} · ${input.days} days\n\nArrival: check in and explore the accommodation area.\nMain sightseeing: group nearby attractions into daily routes${places.length ? `, such as ${places.join(", ")}` : ""}.\nFlexible time: leave room for food, transport and rest.\nDeparture: allow time to reach the airport.\n\nThis template does not verify your dates, preferences, opening hours, fares or entry requirements.`
    : `${input.country} · ${input.days} 天\n\n抵達安排：入住後先熟悉住宿周邊。\n主要遊覽：將相近區域的景點安排在同一天${places.length ? `，可參考${places.join("、")}` : ""}。\n彈性時間：保留用餐、交通與休息時間。\n回程安排：預留前往機場的交通時間。\n\n此範本未依所選日期、偏好查核開放時間、費用或入境規定。`;
  return {
    answer: `${title}\n\n${text}`,
    demo: true,
    source: DEMO_SOURCE,
    sources: [],
  };
}
