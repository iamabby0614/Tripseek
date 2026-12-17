<script setup>
import { translate as tr } from "../i18n";
import { storeToRefs } from "pinia";
import { useTravelStore } from "../stores/travel";
import { assetUrl } from "../services/assetUrl";
defineProps({ expanded: { type: Boolean, default: false } });

const travel = useTravelStore();
const { messages, question, chatting, loading, chatError } =
  storeToRefs(travel);
function safeUrl(value) {
  try {
    const u = new URL(value);
    return u.protocol === "https:" && !u.username && !u.password
      ? u.href
      : null;
  } catch {
    return null;
  }
}
function parts(message) {
  const result = [],
    pattern = /\[\[?([^\]]+)\]?\]\((https?:\/\/[^\s)]+)\)/g;
  let index = 0,
    match;
  while ((match = pattern.exec(message.content))) {
    result.push({ text: message.content.slice(index, match.index) });
    const href = safeUrl(match[2]);
    result.push({
      text: match[1],
      href:
        href && message.sources?.some((s) => safeUrl(s.url) === href)
          ? href
          : null,
    });
    index = pattern.lastIndex;
  }
  result.push({ text: message.content.slice(index) });
  return result;
}
</script>
<template>
  <aside
    id="assistant"
    class="panel scroll-mt-32"
    :class="expanded ? 'sm:p-8' : 'xl:sticky xl:top-28'"
  >
    <div
      class="flex items-center justify-between gap-2 border-b border-line pb-4"
    >
      <h2 class="flex items-center gap-2 font-black text-logo">
        <img
          :src="assetUrl('/images/ai-logo.png')"
          :alt="tr('TripSeek 智慧助手')"
          class="w-12 h-12 object-contain"
        />
        {{ tr("智慧旅遊助手") }}
      </h2>
      <button
        v-if="messages.length"
        @click="travel.clearChat()"
        :disabled="chatting"
        class="text-xs text-muted"
      >
        {{ tr("清除對話") }}
      </button>
    </div>
    <div
      v-if="!messages.length"
      class="my-4 rounded-xl bg-soft/70 p-4 text-sm leading-7"
    >
      {{
        tr(
          "我是 TripSeek 智慧旅遊助手。告訴我喜歡的景點、旅行天數與風格，一起規劃你的下一趟旅行。",
        )
      }}
    </div>
    <div class="my-4 flex flex-wrap gap-2">
      <button
        v-for="q in [
          '第一次自由行適合去哪裡？',
          '安排很多大自然的國家',
          '適合女生獨旅的國家',
        ]"
        :key="q"
        @click="travel.sendQuestion(tr(q))"
        :disabled="chatting || loading"
        class="rounded-lg border border-line px-2.5 py-2 text-xs hover:bg-soft"
      >
        {{ tr(q) }}
      </button>
    </div>
    <div
      class="space-y-4 overflow-y-auto"
      :class="expanded ? 'min-h-[35vh] max-h-[65vh] sm:px-2' : 'max-h-[560px]'"
      role="log"
      :aria-label="tr('旅遊對話')"
      aria-live="polite"
    >
      <article
        v-for="(message, i) in messages"
        :key="i"
        class="rounded-xl p-3 text-sm leading-7"
        :class="
          message.role === 'user' ? 'ml-6 bg-logo text-white' : 'mr-1 bg-page'
        "
      >
        <p
          v-if="message.role === 'user' || message.demo || message.officialOnly"
          class="mb-1 text-[11px] font-bold opacity-70"
        >
          {{
            tr(
              message.role === "user"
                ? "你"
                : message.demo
                  ? "示範助手"
                  : "官方旅遊警示",
            )
          }}
        </p>
        <p
          v-if="message.streaming"
          class="mt-2 text-xs text-logo"
          role="status"
        >
          {{ tr("正在回覆…") }}
        </p>
        <p v-else-if="message.incomplete" class="mt-2 text-xs text-brand">
          {{ tr("回覆尚未完整，請稍後重試。") }}
        </p>
        <p class="whitespace-pre-wrap break-words">
          <template v-for="(part, j) in parts(message)" :key="j"
            ><a
              v-if="part.href"
              :href="part.href"
              target="_blank"
              rel="noopener noreferrer"
              class="font-bold text-brand underline"
              >[{{ part.text }}]</a
            ><template v-else>{{ part.text }}</template></template
          >
        </p>
      </article>
      <p
        v-if="chatting && !messages.some((message) => message.streaming)"
        role="status"
        class="flex items-center gap-2 rounded-xl bg-soft p-4 text-sm text-logo"
      >
        <img
          :src="assetUrl('/images/ai-logo.png')"
          alt=""
          class="h-7 w-7 animate-pulse object-contain"
        />
        {{ tr("正在查詢資料…") }}
      </p>
    </div>
    <p
      v-if="chatError"
      role="alert"
      class="mt-3 rounded-xl bg-soft p-3 text-xs leading-6 text-brand"
    >
      {{ tr(chatError) }}
    </p>
    <form class="mt-4" @submit.prevent="travel.askAI()">
      <label for="ask" class="sr-only"> {{ tr("你的問題") }} </label><textarea
        id="ask"
        v-model="question"
        maxlength="500"
        :disabled="chatting"
        rows="3"
        class="w-full resize-y rounded-xl border border-line p-3 text-sm"
        :placeholder="tr('例如：想去日本五天，喜歡美食和歷史景點')"
      />
      <div class="mt-1 flex items-center justify-between gap-2">
        <button
          class="primary px-4"
          :disabled="loading || chatting || !question.trim()"
        >
          {{ tr("送出") }}
        </button>
      </div>
    </form>
  </aside>
</template>
