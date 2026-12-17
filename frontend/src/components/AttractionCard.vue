<script setup>
import { computed } from "vue";
import { i18n } from "../i18n";
import DestinationImage from "./DestinationImage.vue";
import { attractionIntroduction } from "../services/attractionIntroductions";
const props = defineProps({
  place: { type: Object, required: true },
  flag: String,
  rank: Number,
});
const introduction = computed(() =>
  attractionIntroduction(props.place, i18n.global.locale.value),
);
</script>
<template>
  <article
    class="group grid min-w-0 overflow-hidden rounded-3xl border border-line bg-white shadow-card transition-shadow hover:shadow-soft md:grid-cols-[minmax(0,.85fr)_minmax(0,1.4fr)]"
    data-testid="attraction-card"
  >
    <div class="relative min-w-0 overflow-hidden md:min-h-64">
      <DestinationImage
        :src="place.photo?.image"
        :alt="place.name"
        :flag="flag"
        class="aspect-[16/10] w-full transition-transform duration-300 group-hover:scale-[1.02] md:absolute md:inset-0 md:h-full md:aspect-auto"
      />
      <span
        v-if="rank >= 1 && rank <= 3"
        data-testid="attraction-rank"
        class="absolute left-4 top-4 z-10 flex h-12 w-12 items-center justify-center rounded-full bg-logo text-2xl font-black text-white shadow-lg"
        >{{ rank }}</span
      >
    </div>
    <div class="min-w-0 p-5 sm:p-7 lg:p-8">
      <h3 class="text-2xl font-black leading-tight sm:text-[1.75rem]">
        {{ place.name }}
      </h3>
      <p
        class="mt-4 whitespace-pre-line text-sm leading-7 text-muted sm:text-base sm:leading-8"
      >
        {{ introduction }}
      </p>
    </div>
  </article>
</template>
