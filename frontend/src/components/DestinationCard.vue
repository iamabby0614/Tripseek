<script setup>
import { computed } from "vue";
import { i18n, translate as tr } from "../i18n";
import { useTravelStore } from "../stores/travel";
import { destinationHighlights } from "../services/destinationHighlights";
import DestinationImage from "./DestinationImage.vue";
import { destinationPhotos as photos } from "../services/destinationCatalog";
import { flightReferencePrice } from "../services/flightReferencePrice";
const props = defineProps({
  trip: { type: Object, required: true },
  saved: { type: Boolean, default: false },
});
const travel = useTravelStore();
const airfare = computed(() => flightReferencePrice(props.trip));
const money = (value) =>
  new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 }).format(value);
const highlights = computed(
  () => destinationHighlights(props.trip.id, i18n.global.locale.value).places,
);
const tags = computed(() =>
  (props.trip.themes || []).map((t) =>
    i18n.global.locale.value === "en" ? t.en : t.zh,
  ),
);
</script>
<template>
  <article
    class="group flex min-w-0 flex-col overflow-hidden rounded-2xl border border-line bg-white shadow-card transition hover:-translate-y-0.5 hover:shadow-soft"
  >
    <RouterLink
      :to="`/trip/${trip.id}${saved ? '?saved=1' : ''}`"
      :aria-label="tr(`查看${trip.city}詳情`)"
      ><DestinationImage
        :src="trip.image || photos[trip.id]?.image"
        :fallback-src="photos[trip.id]?.backup.image"
        :alt="tr(`${trip.country} ${trip.city}`)"
        :flag="trip.flag"
        class="h-40 w-full 2xl:h-48"
    /></RouterLink>
    <div class="flex flex-1 flex-col p-4">
      <p class="text-xs font-bold text-logo">{{ tr(trip.country) }}</p>
      <h3 class="mt-1 text-xl font-black">
        {{ trip.flag }} {{ tr(trip.city) }}
      </h3>
      <p class="mt-2 text-xs leading-6 text-muted">{{ tr(trip.tagline) }}</p>
      <div v-if="tags.length" class="mt-3 flex flex-wrap gap-2">
        <span
          v-for="tag in tags"
          :key="tag"
          class="rounded-full bg-soft px-2.5 py-1 text-xs text-brand"
          >{{ tag }}</span
        >
      </div>
      <p v-if="trip.recommendation_reason" class="mt-3 rounded-xl bg-soft p-3 text-xs leading-6 text-brand">{{ trip.recommendation_reason }}</p>
      <p class="mt-4 text-xs font-bold">{{ tr("景點靈感") }}</p>
      <ul class="mt-2 space-y-1 text-xs leading-6 text-muted">
        <li v-for="place in highlights.slice(0, 3)" :key="place">
          · {{ place }}
        </li>
      </ul>
      <div
        v-if="airfare !== null"
        class="mt-4 rounded-xl bg-soft p-3"
        data-testid="flight-reference-price"
      >
        <p class="text-xs font-bold">
          {{ tr(trip.is_demo ? "來回機票展示價" : "來回機票參考價") }}
        </p>
        <strong class="mt-1 block text-2xl font-black text-logo"
          >NT$ {{ money(airfare) }}</strong
        >
        <p class="mt-1 text-xs text-muted">{{ tr("每人・來回") }}</p>
      </div>
      <div class="mt-auto flex gap-2 pt-4">
        <RouterLink
          :to="`/trip/${trip.id}${saved ? '?saved=1' : ''}`"
          class="primary min-h-10 flex-1 px-2 py-2 text-xs"
          >{{ tr("探索景點與攻略") }}</RouterLink
        ><button
          @click="travel.toggleFavorite(trip)"
          :disabled="travel.pendingFavoriteIds.has(trip.id)"
          :aria-busy="travel.pendingFavoriteIds.has(trip.id)"
          :aria-label="
            tr(
              `${travel.favoriteIds.has(trip.id) ? '移除收藏' : '收藏'}${trip.city}`,
            )
          "
          :aria-pressed="travel.favoriteIds.has(trip.id)"
          class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-line text-xl"
          :class="
            travel.favoriteIds.has(trip.id) ? 'text-rose-500' : 'text-logo'
          "
        >
          {{ travel.favoriteIds.has(trip.id) ? "♥" : "♡" }}
        </button>
      </div>
    </div>
  </article>
</template>
