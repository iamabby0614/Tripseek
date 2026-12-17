<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref } from "vue";
import { i18n, setLanguage, translate as tr } from "../i18n";

const language = i18n.global.locale;
const open = ref(false),
  root = ref(null),
  trigger = ref(null),
  choices = ref([]);
const languages = [
  { code: "zh-TW", name: "繁中", short: "中", lang: "zh-Hant" },
  { code: "en", name: "EN", short: "EN", lang: "en" },
];

function close(restoreFocus = false) {
  open.value = false;
  if (restoreFocus) trigger.value?.focus();
}
function choose(code) {
  setLanguage(code);
  close(true);
}
async function focusChoice(index) {
  open.value = true;
  await nextTick();
  choices.value[(index + languages.length) % languages.length]?.focus();
}
function outside(event) {
  if (open.value && !root.value?.contains(event.target)) close();
}
function focusOut(event) {
  if (!root.value?.contains(event.relatedTarget)) close();
}
onMounted(() => document.addEventListener("pointerdown", outside));
onBeforeUnmount(() => document.removeEventListener("pointerdown", outside));
</script>

<template>
  <div
    ref="root"
    class="relative shrink-0"
    @focusout="focusOut"
    @keydown.esc.stop.prevent="close(true)"
  >
    <button
      ref="trigger"
      type="button"
      :aria-label="tr('切換語言')"
      :title="tr('切換語言')"
      :aria-expanded="open"
      aria-controls="site-language-options"
      class="flex h-11 w-11 items-center justify-center rounded-full border text-logo transition-colors duration-150 hover:border-logo/40 hover:bg-accent-soft motion-reduce:transition-none"
      :class="open ? 'border-logo/40 bg-accent-soft' : 'border-line bg-white'"
      @click="open = !open"
      @keydown.down.prevent="focusChoice(0)"
      @keydown.up.prevent="focusChoice(languages.length - 1)"
    >
      <svg
        width="22"
        height="22"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="1.6"
        stroke-linecap="round"
        stroke-linejoin="round"
        aria-hidden="true"
      >
        <circle cx="12" cy="12" r="9" />
        <path d="M3 12h18M12 3a16 16 0 0 1 0 18 16 16 0 0 1 0-18Z" />
      </svg>
    </button>
    <div
      v-if="open"
      id="site-language-options"
      role="group"
      :aria-label="tr('選擇語言')"
      class="absolute right-0 top-full z-50 mt-3 w-max max-w-[calc(100vw-2rem)] rounded-2xl border border-line bg-white p-2 shadow-soft"
    >
      <button
        v-for="(item, index) in languages"
        :key="item.code"
        :ref="
          (el) => {
            choices[index] = el;
          }
        "
        type="button"
        :lang="item.lang"
        :aria-pressed="language === item.code"
        class="flex w-full items-center gap-3 rounded-xl px-3 py-3 text-left text-sm transition-colors hover:bg-soft motion-reduce:transition-none"
        :class="
          language === item.code
            ? 'bg-accent-soft font-bold text-brand'
            : 'text-ink'
        "
        @click="choose(item.code)"
        @keydown.down.prevent="focusChoice(index + 1)"
        @keydown.up.prevent="focusChoice(index - 1)"
      >
        <!-- <span aria-hidden="true"
          class="flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-white text-[11px] font-semibold text-muted">{{
            item.short }}</span> -->
        <span class="flex-1">{{ item.name }}</span>
      </button>
    </div>
  </div>
</template>
