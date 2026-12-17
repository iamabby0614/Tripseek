<script setup>
import { computed, onMounted, onServerPrefetch, watch } from "vue";
import { useRoute } from "vue-router";
import { translate as tr, i18n } from "../i18n";
import { useTravelStore } from "../stores/travel";
import DestinationImage from "../components/DestinationImage.vue";
import AttractionCard from "../components/AttractionCard.vue";
import { destinationHighlights } from "../services/destinationHighlights";
import {
  allCatalog as catalog,
  attractionPhotos,
  destinationPhotos,
  loadAttractionPhotos,
} from "../services/destinationCatalog";
import { loadAttractionIntroductions } from "../services/attractionIntroductions";
const route = useRoute(),
  store = useTravelStore();
const loadDetails = () =>
  Promise.all([
    loadAttractionPhotos(),
    loadAttractionIntroductions(route.params.id),
  ]);
onMounted(() => void loadDetails());
onServerPrefetch(loadDetails);
watch(
  () => route.params.id,
  () => void loadDetails(),
);
const trip = computed(
  () =>
    (route.query.saved ? store.saved : store.destinations).find(
      (d) => d.id === Number(route.params.id),
    ) || catalog.find((d) => d.id === Number(route.params.id)),
);
const highlights = computed(() =>
  destinationHighlights(trip.value?.id, i18n.global.locale.value),
);
const attractions = computed(() =>
  highlights.value.attractions
    .slice(0, 6)
    .map((place, index) => ({
      ...place,
      introduction_key: `${trip.value.id}-${index}`,
      photo: attractionPhotos[`${trip.value.id}-${index}`],
    })),
);
const canSave = computed(
  () =>
    store.favoriteIds.has(trip.value?.id) ||
    store.destinations.some((d) => d.id === trip.value?.id),
);
</script>
<template>
  <main class="mx-auto max-w-7xl px-5 py-8 sm:px-10">
    <RouterLink to="/" class="primary mb-7 text-sm">{{
      tr("返回目的地搜尋")
    }}</RouterLink>
    <template v-if="trip">
      <div class="mb-6 flex items-center justify-between gap-4">
        <h1 class="text-3xl font-black sm:text-4xl">
          {{ tr(trip.country) }} - {{ tr(trip.city) }}
        </h1>
        <button
          :disabled="store.pendingFavoriteIds.has(trip.id) || !canSave"
          :aria-busy="store.pendingFavoriteIds.has(trip.id)"
          @click="store.toggleFavorite(trip)"
          :aria-pressed="store.favoriteIds.has(trip.id)"
          :aria-label="
            tr(store.favoriteIds.has(trip.id) ? '移除收藏' : '收藏這趟旅程')
          "
          class="flex h-12 w-12 shrink-0 items-center justify-center rounded-full border border-line text-3xl disabled:opacity-40"
          :class="
            store.favoriteIds.has(trip.id) ? 'text-rose-500' : 'text-logo'
          "
        >
          {{ store.favoriteIds.has(trip.id) ? "♥" : "♡" }}
        </button>
      </div>
      <p
        v-if="trip.is_demo"
        role="status"
        class="mb-6 rounded-xl bg-soft p-4 text-sm text-brand"
      >
        {{ tr("展示模式") }}
      </p>
      <DestinationImage
        :src="trip.image || destinationPhotos[trip.id]?.image"
        :fallback-src="destinationPhotos[trip.id]?.backup.image"
        :alt="tr(trip.city)"
        :flag="trip.flag"
        class="mb-8 h-64 w-full rounded-3xl sm:h-80"
      />
      <section class="mb-7 min-w-0">
        <h2 class="text-2xl font-black">{{ tr("六個精選景點") }}</h2>
        <div class="mt-6 grid gap-6" data-testid="attraction-cards">
          <AttractionCard
            v-for="(place, index) in attractions"
            :key="place.name"
            :place="place"
            :flag="trip.flag"
            :rank="index + 1"
          />
        </div>
      </section>
    </template>
    <p v-else class="panel">{{ tr("目前沒有這筆旅程資料") }}</p>
  </main>
</template>
