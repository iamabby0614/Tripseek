<script setup>
import { computed, onMounted, onUnmounted } from "vue";
import { storeToRefs } from "pinia";
import { translate as tr } from "../i18n";
import { useTravelStore } from "../stores/travel";
import DestinationCard from "../components/DestinationCard.vue";
import LocalizedDateInput from "../components/LocalizedDateInput.vue";
import AssistantPanel from "../components/AssistantPanel.vue";
import DestinationCardSkeleton from "../components/DestinationCardSkeleton.vue";
import { refreshCatalog } from "../services/destinationCatalog";
const travel = useTravelStore();
const {
  form,
  error,
  countries,
  page,
  pageCount,
  visibleDestinations,
  destinations,
} = storeToRefs(travel);
const searching = computed(
  () => travel.loading || travel.booting || travel.refreshingResults,
);
let catalogTimer;
onMounted(() => {
  travel.initialize();
  catalogTimer = setInterval(() => {
    if (document.visibilityState !== "hidden") void refreshCatalog();
  }, 60000);
});
onUnmounted(() => clearInterval(catalogTimer));
</script>
<template>
  <section
    class="bg-[linear-gradient(90deg,rgba(40,35,24,.60),rgba(73,51,31,.14)),url('/images/valley-sunset-4k.webp')] bg-cover bg-[position:center_48%] px-5 py-12 sm:px-8"
  >
    <div class="mx-auto max-w-[1536px]">
      <h1 class="text-3xl font-black tracking-wide text-white sm:text-4xl">
        {{ tr("知道預算，還沒決定去哪裡？") }}
      </h1>
      <p class="mt-4 max-w-2xl text-sm leading-7 text-white">
        {{ tr("輸入來回機票預算，探索符合票價條件的目的地與景點。") }}
      </p>
      <form
        @submit.prevent="travel.search()"
        class="mt-7 grid items-end gap-4 rounded-2xl bg-white p-5 shadow-lg sm:grid-cols-2 xl:grid-cols-[1fr_1fr_1fr_1fr_1fr_auto]"
      >
        <label class="text-xs text-muted"
          >{{ tr("出發地")
          }}<select
            v-model="form.origin"
            class="mt-2 block w-full rounded-lg border border-gray-300 p-3 text-sm text-ink"
          >
            <option value="台北 (TPE)">{{ tr("台北 (TPE)") }}</option>
            <option value="高雄 (KHH)">{{ tr("高雄 (KHH)") }}</option>
          </select></label
        >
        <label class="text-xs text-muted"
          >{{ tr("目的地")
          }}<select
            v-model="form.country"
            class="mt-2 block w-full rounded-lg border border-gray-300 p-3 text-sm text-ink"
          >
            <option value="">{{ tr("所有目的地") }}</option>
            <option
              v-for="country in countries"
              :key="country"
              :value="country"
            >
              {{ tr(country) }}
            </option>
          </select></label
        >
        <label class="text-xs text-muted"
          >{{ tr("出發日期")
          }}<LocalizedDateInput
            v-model="form.start"
            :min="travel.today"
            required
            class="block w-full rounded-lg border border-gray-300 p-3 text-sm text-ink"
        /></label>
        <label class="text-xs text-muted"
          >{{ tr("回程日期")
          }}<LocalizedDateInput
            v-model="form.end"
            :min="form.start || travel.today"
            required
            class="block w-full rounded-lg border border-gray-300 p-3 text-sm text-ink"
        /></label>
        <label class="text-xs text-muted"
          >{{ tr("每人來回機票預算（NT$）")
          }}<input
            v-model="form.budget"
            type="text"
            inputmode="numeric"
            pattern="[0-9]+"
            required
            maxlength="8"
            class="mt-2 block w-full rounded-lg border border-gray-300 p-3 text-sm text-ink"
        /></label>
        <button class="primary px-6 py-3" :disabled="searching">
          {{ tr("尋找目的地") }}
        </button>
      </form>
    </div>
  </section>
  <main class="mx-auto max-w-[1600px] px-4 py-8 sm:px-6">
    <div class="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
      <section id="results" class="min-w-0 scroll-mt-24">
        <h2 class="mb-5 text-2xl font-black text-ink">
          {{ tr("適合你預算的國家") }}
        </h2>
        <p
          v-if="error"
          role="alert"
          class="mb-4 rounded-xl bg-soft p-4 text-brand"
        >
          {{ tr(error) }}
        </p>
        <p
          v-if="!searching && travel.searchMeta?.notice"
          role="status"
          class="mb-4 rounded-xl bg-soft p-4 text-sm"
        >
          {{ tr(travel.searchMeta.notice) }}
        </p>
        <div
          data-testid="destination-grid"
          class="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
          :aria-busy="searching"
        >
          <template v-if="searching"
            ><DestinationCardSkeleton v-for="n in 4" :key="n" /></template
          ><template v-else
            ><DestinationCard
              v-for="trip in visibleDestinations"
              :key="trip.id"
              :trip="trip"
          /></template>
        </div>
        <p
          v-if="
            !destinations.length &&
            !error &&
            !searching &&
            !travel.refreshingResults
          "
          class="panel text-center"
        >
          {{ tr("目前沒有符合條件的目的地，請調整搜尋條件。") }}
        </p>
        <nav
          v-if="!searching && destinations.length && pageCount > 1"
          :aria-label="tr('目的地分頁')"
          class="mt-6 flex flex-wrap justify-center gap-2"
        >
          <button
            class="secondary"
            :disabled="page === 1"
            @click="travel.setPage(page - 1)"
          >
            ◀</button
          ><button
            v-for="n in pageCount"
            :key="n"
            @click="travel.setPage(n)"
            :aria-current="page === n ? 'page' : undefined"
            class="rounded-lg border border-line px-4 py-2 text-sm"
            :class="page === n ? 'bg-logo text-white' : 'bg-white'"
          >
            {{ n }}</button
          ><button
            class="secondary"
            :disabled="page === pageCount"
            @click="travel.setPage(page + 1)"
          >
            ▶
          </button>
        </nav>
      </section>
      <AssistantPanel />
    </div>
  </main>
</template>
