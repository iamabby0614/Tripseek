<script setup>
import { translate as tr } from "../i18n";
import { onMounted } from "vue";
import { useTravelStore } from "../stores/travel";
import DestinationCard from "../components/DestinationCard.vue";
const travel = useTravelStore();
onMounted(() => travel.initialize(false));
const refresh = () => travel.loadFavorites().catch(() => {});
</script>
<template>
  <main class="mx-auto max-w-[1440px] px-5 py-10 sm:px-8">
    <div class="mb-7 flex flex-wrap items-center justify-between gap-4">
      <div>
        <h1 class="text-3xl font-black">
          <span class="text-rose-500">♥</span> {{ tr("我的旅行收藏") }}
        </h1>
      </div>
    </div>
    <div
      v-if="travel.favoritesError"
      role="alert"
      class="mb-5 rounded-xl bg-soft p-4 text-sm text-brand"
    >
      {{ tr(travel.favoritesError) }}
      <button @click="refresh" class="underline">
        {{ tr("重試資料庫連線") }}
      </button>
    </div>
    <p
      v-if="travel.booting && !travel.saved.length"
      role="status"
      class="panel"
    >
      {{ tr("正在讀取收藏…") }}
    </p>
    <div
      v-else-if="travel.saved.length"
      class="grid gap-5 sm:grid-cols-2 lg:grid-cols-4"
    >
      <DestinationCard v-for="d in travel.saved" :key="d.id" :trip="d" saved />
    </div>
    <div v-else-if="!travel.favoritesError" class="panel py-16 text-center">
      <p class="text-xl font-bold">{{ tr("你的下一趟旅程，還等著被發現") }}</p>

      <RouterLink to="/" class="primary mt-5">
        {{ tr("探索目的地") }}
      </RouterLink>
    </div>
  </main>
</template>
