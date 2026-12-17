<script setup>
import { translate as tr } from "./i18n";
import LanguageSwitcher from "./components/LanguageSwitcher.vue";
import { assetUrl } from "./services/assetUrl";
import { onMounted } from "vue";
import { useRoute } from "vue-router";
import { storeToRefs } from "pinia";
import { useTravelStore } from "./stores/travel";
const store = useTravelStore();
const { toast } = storeToRefs(store);
const route = useRoute();
onMounted(() => store.initialize(route.name === "home"));
</script>
<template>
  <header
    class="sticky top-0 z-30 shrink-0 border-b border-line bg-surface/95 backdrop-blur"
  >
    <div
      class="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-x-8 gap-y-3 px-[2vw] py-4"
    >
      <RouterLink
        to="/"
        class="flex items-center text-ink"
        :aria-label="tr('TripSeek 首頁')"
      >
        <span class="brand-english whitespace-nowrap">tripseek</span>
      </RouterLink>
      <div class="flex min-w-0 max-w-full items-center gap-4 sm:gap-6">
        <nav
          class="flex min-w-0 items-center gap-5 overflow-x-auto whitespace-nowrap pb-1 text-sm font-bold sm:gap-7"
          :aria-label="tr('主選單')"
        >
          <RouterLink to="/"> {{ tr("首頁") }} </RouterLink>
          <RouterLink :to="{ path: '/', hash: '#results' }">
            {{ tr("探索目的地") }}
          </RouterLink>
          <RouterLink to="/favorites"> {{ tr("我的收藏") }} </RouterLink>
          <RouterLink to="/guides"> {{ tr("智慧行程規劃") }} </RouterLink>
          <RouterLink
            to="/assistant"
            class="flex items-center gap-1.5 text-logo"
          >
            <img
              :src="assetUrl('/images/ai-logo.png')"
              :alt="tr('TripSeek 智慧助手')"
              class="w-12 h-12 object-contain"
            />
            {{ tr("智慧旅遊助手") }}
          </RouterLink>
        </nav>
        <LanguageSwitcher />
      </div>
    </div>
  </header>
  <div class="min-w-0 flex-1">
    <RouterView />
  </div>
  <div
    v-if="toast"
    role="status"
    class="fixed right-5 bottom-5 left-5 z-50 rounded-2xl bg-ink p-4 text-white shadow-soft sm:left-auto sm:max-w-md"
  >
    {{ tr(toast) }}
  </div>
</template>
