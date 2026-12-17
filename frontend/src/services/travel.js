import { i18n } from "../i18n";
import { apiUrl } from "./apiUrl";
import {
  demoSearch,
  demoAnswer,
  demoOnly,
  useDemoNow,
  fallbackAllowed,
  pauseUnavailableService,
} from "./demoFallback";
async function request(path, { timeoutMs = 210000, signal, ...options } = {}) {
  const controller = new AbortController(),
    timer = setTimeout(() => controller.abort(), timeoutMs);
  const abort = () => controller.abort();
  if (signal?.aborted) abort();
  else signal?.addEventListener("abort", abort, { once: true });
  try {
    const response = await fetch(apiUrl(path), {
      ...options,
      headers: { "Content-Type": "application/json" },
      signal: controller.signal,
    });
    const data = await response.json().catch(() => {
      throw Object.assign(
        Error("後端服務未就緒，請確認 Flask 與 MySQL 已啟動。"),
        { unavailable: true },
      );
    });
    if (!response.ok)
      throw Object.assign(
        new Error(
          data.error || "後端服務未就緒，請確認 Flask 與 MySQL 已啟動。",
        ),
        {
          status: response.status,
          unavailable: response.status >= 500 || response.status === 404,
        },
      );
    return data;
  } catch (error) {
    if (error.name === "AbortError")
      throw Object.assign(new Error("查詢逾時，請稍後重試。"), {
        unavailable: true,
      });
    if (error instanceof TypeError)
      throw Object.assign(new Error("無法連接後端，請確認 Flask 已啟動。"), {
        unavailable: true,
      });
    throw error;
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", abort);
  }
}
const budgetSearchCache = new Map(),
  pendingBudgetSearches = new Map();
const searchForms = new Map();
function budgetFallback(result, form) {
  if (
    result?.search_status === "failed" &&
    (result.fallback_reason === "quota" || /額度/.test(result.notice || ""))
  ) {
    pauseUnavailableService("flights");
    return demoSearch(form);
  }
  return result;
}
function validAirfareRecommendations(result, budget) {
  return (
    result?.budget_type === "airfare" &&
    Array.isArray(result.destinations) &&
    Array.isArray(result.comparisons) &&
    result.demo === false &&
    result.destinations.every(
      (d) =>
        d.status === "fits" &&
        d.currency === "TWD" &&
        !d.is_demo &&
        Number.isFinite(d.price) &&
        d.price > 0 &&
        d.price <= budget,
    )
  );
}
// Prices and catalog content stay local; the model supplies only IDs and reasons.
const aiRecommendationCache = new Map();
async function searchAiDestinations(payload, signal) {
  const display = demoSearch(payload);
  const en = payload.locale === 'en';
  const fallback = (quota = false) => ({...display, recommendation_source:'display',
    notice:en ? (quota ? 'AI allowance reached. Showing demo recommendations and sample airfares.' : 'AI unavailable. Showing demo recommendations and sample airfares.')
      : (quota ? 'AI 額度不足，改用展示推薦；機票為展示價。' : 'AI 暫時無法連線，改用展示推薦；機票為展示價。')});
  if (!display.destinations.length) return display;
  const key = JSON.stringify(payload);
  const cached = aiRecommendationCache.get(key);
  if (cached && Date.now()-cached.at < 300000) return structuredClone(cached.result);
  try {
    const response = await request('/recommendations/ai', {method:'POST',body:JSON.stringify(payload),signal,timeoutMs:120000});
    const allowed = new Map(display.destinations.map(d=>[d.id,d]));
    if (response.recommendation_source !== 'openrouter' || !Array.isArray(response.recommendations) ||
        !response.recommendations.length || response.recommendations.length > 12 ||
        new Set(response.recommendations.map(r=>r.id)).size !== response.recommendations.length ||
        response.recommendations.some(r=>!allowed.has(r.id)||typeof r.reason !== 'string'||!r.reason.trim()||r.reason.length>180))
      throw Object.assign(Error('Invalid AI recommendation'),{unavailable:true});
    const result = {...display, recommendation_source:'openrouter',
      destinations:response.recommendations.map(r=>({...allowed.get(r.id),recommendation_reason:r.reason})),
      notice:en ? 'AI recommendations · Airfares are display samples, not live quotes.' : 'AI 推薦・機票為展示價，非即時報價。'};
    if (aiRecommendationCache.size >= 30) aiRecommendationCache.delete(aiRecommendationCache.keys().next().value);
    aiRecommendationCache.set(key,{at:Date.now(),result});
    return structuredClone(result);
  } catch (error) {
    if (signal?.aborted || !fallbackAllowed(error)) throw error;
    return fallback([402,429].includes(error.status));
  }
}
export async function searchBudgetTrips(form, { signal, recommend = true } = {}) {
  const payload = {
    ...form,
    budget_type: "airfare",
    locale: i18n.global.locale.value,
  };
  if (import.meta.env.MODE === "hybrid" && !demoOnly())
    return recommend ? searchAiDestinations(payload, signal) : demoSearch(payload);
  if (useDemoNow("flights")) return demoSearch(payload);
  const key = JSON.stringify([
    payload.origin,
    payload.start,
    payload.end,
    payload.country,
    payload.budget,
    payload.locale,
    payload.budget_type,
  ]);
  const cached = budgetSearchCache.get(key);
  if (!signal && cached && Date.now() - cached.at < 45000)
    return structuredClone(cached.value);
  if (!signal && pendingBudgetSearches.has(key))
    return structuredClone(await pendingBudgetSearches.get(key));
  const task = (async () => {
    let result;
    try {
      result = await request("/recommendations/search", {
        method: "POST",
        body: JSON.stringify(payload),
        signal,
        timeoutMs: 20000,
      });
    } catch (error) {
      if (signal?.aborted || !fallbackAllowed(error)) throw error;
      pauseUnavailableService("flights");
      return demoSearch(payload);
    }
    const fallback = budgetFallback(result, payload);
    if (fallback !== result) return fallback;
    if (!validAirfareRecommendations(result, form.budget))
      throw Error("機票資料不完整，請重新搜尋。");
    if (result.search_id) {
      if (searchForms.size >= 100)
        searchForms.delete(searchForms.keys().next().value);
      searchForms.set(result.search_id, payload);
    }
    if (
      !result.partial &&
      !result.pending_count &&
      !["running", "failed"].includes(result.search_status)
    ) {
      if (budgetSearchCache.size >= 30)
        budgetSearchCache.delete(budgetSearchCache.keys().next().value);
      budgetSearchCache.set(key, {
        at: Date.now(),
        value: structuredClone(result),
      });
    }
    return result;
  })();
  if (!signal) pendingBudgetSearches.set(key, task);
  try {
    return structuredClone(await task);
  } finally {
    if (!signal) pendingBudgetSearches.delete(key);
  }
}
export async function getBudgetProgress(searchId, budget, { signal } = {}) {
  const form = searchForms.get(searchId);
  let result;
  try {
    result = await request(
      "/recommendations/progress/" +
        encodeURIComponent(searchId) +
        "?budget=" +
        encodeURIComponent(budget),
      { signal, timeoutMs: 5000 },
    );
  } catch (error) {
    if (signal?.aborted || !form || !fallbackAllowed(error)) throw error;
    pauseUnavailableService("flights");
    return demoSearch({ ...form, budget });
  }
  if (form) {
    const fallback = budgetFallback(result, { ...form, budget });
    if (fallback !== result) return fallback;
  }
  if (!validAirfareRecommendations(result, budget))
    throw Error("機票資料不完整，請重新搜尋。");
  return result;
}
export { getFavorites, addFavorite, removeFavorite } from "./favorites";
let assistantFallbackReason = 'unavailable';
function assistantExample(question, reason) {
  const locale = i18n.global.locale.value;
  const messages = locale === 'en'
    ? {demo:'This site is running in demo mode; no LLM request was made.', quota:'The AI quota or daily allowance has been reached.', unavailable:'The AI backend could not be reached or could not complete the response. Please try again later.'}
    : {demo:'此網站目前為純展示模式，這次沒有呼叫 LLM。', quota:'AI 額度或每日體驗次數已達上限。', unavailable:'AI 後端未連線或暫時無法完成回覆，請稍後再試。'};
  const result = demoAnswer(question, locale);
  return {...result, fallback_reason:reason, answer:`${messages[reason]}\n\n${result.answer}`};
}
export async function askAssistant(question, searchId, history = [], onDelta) {
  if (useDemoNow("assistant"))
    return assistantExample(question, demoOnly() ? 'demo' : assistantFallbackReason);
  const body = JSON.stringify({
    question,
    search_id: searchId,
    history,
    locale: i18n.global.locale.value,
  });
  try {
    if (onDelta) return await streamAssistant(body, onDelta);
    return await request("/chat", {
      method: "POST",
      body,
    });
  } catch (error) {
    if (!fallbackAllowed(error)) throw error;
    assistantFallbackReason = [402,429].includes(error.status) || /額度|使用上限/.test(error.message) ? 'quota' : 'unavailable';
    pauseUnavailableService("assistant");
    return assistantExample(question, assistantFallbackReason);
  }
}
async function streamAssistant(body, onDelta) {
  const controller = new AbortController(),
    timer = setTimeout(() => controller.abort(), 150000);
  let reader;
  try {
    const response = await fetch(apiUrl("/chat"), {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/x-ndjson",
      },
      body,
      signal: controller.signal,
    });
    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      throw Object.assign(
        Error(data.error || "智慧助手暫時無法回覆，請稍後重試。"),
        {
          status: response.status,
          unavailable: response.status >= 500 || response.status === 404,
        },
      );
    }
    reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "",
      result,
      done = false;
    function accept(line) {
      if (!line.trim()) return;
      const event = JSON.parse(line);
      if (event.error)
        throw Object.assign(Error(event.error), {
          status: event.status,
          unavailable: event.status >= 500 || event.code === 'assistant_unavailable',
        });
      if (typeof event.delta === "string") onDelta(event.delta);
      if (event.done && event.result?.answer) {
        result = event.result;
        done = true;
      }
    }
    while (true) {
      const chunk = await reader.read();
      if (chunk.done) break;
      buffer += decoder.decode(chunk.value, { stream: true });
      let index;
      while ((index = buffer.indexOf("\n")) >= 0) {
        accept(buffer.slice(0, index));
        buffer = buffer.slice(index + 1);
      }
    }
    buffer += decoder.decode();
    if (buffer.trim()) accept(buffer);
    if (!done) throw Error("OpenRouter 回覆中斷，請稍後重試。");
    return result;
  } catch (error) {
    controller.abort();
    if (error.name === "AbortError")
      throw Object.assign(Error("查詢逾時，請稍後重試。"), {
        unavailable: true,
      });
    if (error instanceof TypeError || error instanceof SyntaxError)
      throw Object.assign(Error("無法連接後端，請確認 Flask 已啟動。"), {
        unavailable: true,
      });
    throw error;
  } finally {
    clearTimeout(timer);
    reader?.releaseLock();
  }
}
