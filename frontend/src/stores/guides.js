import { defineStore } from "pinia";
import { ref, reactive } from "vue";
import { i18n } from "../i18n";
import { apiUrl } from "../services/apiUrl";
import {
  demoGuide,
  useDemoNow,
  fallbackAllowed,
  pauseUnavailableService,
} from "../services/demoFallback";
export const useGuidesStore = defineStore("guides", () => {
  const form = reactive({
    country: "日本",
    days: 5,
    departure: "",
    preferences: "",
  });
  const loading = ref(false),
    error = ref(""),
    result = ref(null),
    submitted = ref(null);
  async function generate() {
    if (loading.value) return;
    loading.value = true;
    error.value = "";
    result.value = null;
    const controller = new AbortController(),
      timer = setTimeout(() => controller.abort(), 120000);
    const input = { ...form, locale: i18n.global.locale.value };
    try {
      if (useDemoNow("assistant")) {
        result.value = demoGuide(input);
        submitted.value = input;
        return;
      }
      const response = await fetch(apiUrl("/guides"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(input),
        signal: controller.signal,
      });
      const data = await response.json().catch(() => {
        throw Object.assign(Error("攻略服務無法連線。"), { unavailable: true });
      });
      if (!response.ok)
        throw Object.assign(Error(data.error || "攻略分析失敗，請重試。"), {
          status: response.status,
          unavailable: response.status >= 500 || response.status === 404,
        });
      if (!data.answer || data.demo !== false)
        throw Error("未取得有效的 AI 攻略。");
      result.value = data;
      submitted.value = input;
    } catch (e) {
      if (fallbackAllowed(e)) {
        pauseUnavailableService("assistant");
        result.value = demoGuide(input);
        submitted.value = input;
      } else
        error.value =
          e.name === "AbortError" ? "攻略分析逾時，請稍後重試。" : e.message;
    } finally {
      clearTimeout(timer);
      loading.value = false;
    }
  }
  return { form, loading, error, result, submitted, generate };
});
