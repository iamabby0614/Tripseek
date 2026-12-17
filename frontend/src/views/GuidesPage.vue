<script setup>
import { translate as tr } from "../i18n";
import { computed, watch } from "vue";
import { useRoute } from "vue-router";
import LocalizedDateInput from "../components/LocalizedDateInput.vue";
import { useGuidesStore } from "../stores/guides";
import { assetUrl } from "../services/assetUrl";
import catalog from "../../../shared/explore.json";
const ai = useGuidesStore();
const route = useRoute();
watch(
  () => route.query,
  (query) => {
    if (typeof query.country === "string" && query.country.trim().length <= 60)
      ai.form.country = query.country;
    if (
      Number.isInteger(Number(query.days)) &&
      Number(query.days) >= 1 &&
      Number(query.days) <= 60
    )
      ai.form.days = Number(query.days);
    if (
      typeof query.departure === "string" &&
      /^\d{4}-\d{2}-\d{2}$/.test(query.departure)
    )
      ai.form.departure = query.departure;
    if (
      typeof query.preferences === "string" &&
      query.preferences.length <= 300
    )
      ai.form.preferences = query.preferences;
  },
  { immediate: true },
);
const countries = [...new Set(catalog.map((d) => d.country))];
const countryInput = computed({
  get: () =>
    countries.includes(ai.form.country) ? tr(ai.form.country) : ai.form.country,
  set: (value) => {
    ai.form.country =
      countries.find((country) => tr(country) === value) || value;
  },
});
</script>
<template>
  <main class="mx-auto max-w-6xl px-5 py-12">
    <div class="mb-6 flex items-center gap-4">
      <img
        :src="assetUrl('/images/cat2.png')"
        alt="cat"
        class="w-18 h-18 object-contain"
      />
      <div>
        <p class="text-sm font-bold tracking-widest text-brand">
          {{ tr("旅行筆記") }}
        </p>
        <h1 class="mt-2 text-3xl font-black">{{ tr("智慧行程規劃") }}</h1>
      </div>
    </div>
    <section class="panel mb-8">
      <form
        @submit.prevent="ai.generate"
        class="mt-2 grid gap-4 sm:grid-cols-3"
      >
        <label class="text-sm">
          {{ tr("國家／城市") }}
          <input
            v-model="countryInput"
            required
            maxlength="60"
            list="guide-countries"
            class="mt-2 w-full rounded-lg border border-line p-3" /><datalist
            id="guide-countries"
          >
            <option v-for="c in countries" :key="c" :value="tr(c)" /></datalist
        ></label>
        <label class="text-sm">
          {{ tr("旅行天數") }}
          <input
            v-model.number="ai.form.days"
            type="number"
            min="1"
            max="60"
            required
            class="mt-2 w-full rounded-lg border border-line p-3"
        /></label>
        <label class="text-sm">
          {{ tr("出發日期（選填）") }}
          <LocalizedDateInput
            v-model="ai.form.departure"
            class="w-full rounded-lg border border-line p-3"
        /></label>
        <label class="text-sm sm:col-span-3">
          {{ tr("旅行偏好") }}
          <textarea
            v-model="ai.form.preferences"
            maxlength="300"
            rows="2"
            :placeholder="tr('例如：第一次自由行、喜歡海邊、喜歡大自然的景點')"
            class="mt-2 w-full rounded-lg border border-line p-3"
          />
        </label>
        <button class="primary sm:col-span-3" :disabled="ai.loading">
          {{ tr(ai.loading ? "正在撰寫攻略…" : "產生我的 AI 攻略") }}
        </button>
      </form>
      <p v-if="ai.loading" role="status" class="mt-4 text-sm text-brand">
        {{ tr("正在搜尋中...") }}
      </p>
      <p
        v-if="ai.error"
        role="alert"
        class="mt-4 rounded-lg bg-soft p-4 text-brand"
      >
        {{ tr(ai.error) }}
      </p>
      <article v-if="ai.result" class="mt-6 border-t border-line pt-6">
        <h3 class="text-xl font-bold">
          {{ tr(ai.submitted.country) }} · {{ tr(ai.submitted.days) }}
          {{ tr("天旅行攻略") }}
        </h3>
        <p class="mt-4 whitespace-pre-wrap text-sm leading-8">
          {{ ai.result.answer }}
        </p>
      </article>
    </section>
  </main>
</template>
