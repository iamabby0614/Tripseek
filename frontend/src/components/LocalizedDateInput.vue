<script setup>
import { computed, ref, watch } from "vue";
import { i18n, translate as tr } from "../i18n";

defineOptions({ inheritAttrs: false });
const props = defineProps({
  modelValue: { type: String, default: "" },
  min: String,
  max: String,
  required: Boolean,
});
const emit = defineEmits(["update:modelValue"]);
const textInput = ref(null),
  picker = ref(null),
  draft = ref(props.modelValue);
const placeholder = computed(() =>
  i18n.global.locale.value === "en" ? "YYYY / MM / DD" : "年 / 月 / 日",
);
watch(
  () => props.modelValue,
  (value) => {
    draft.value = value;
  },
);

function validate() {
  const value = draft.value.trim().replace(/\s/g, "").replace(/\//g, "-");
  let error = "";
  if (value) {
    const match = value.match(/^(\d{4})-(\d{2})-(\d{2})$/);
    const date = new Date(`${value}T00:00:00Z`);
    if (
      !match ||
      !Number.isFinite(date.getTime()) ||
      date.toISOString().slice(0, 10) !== value
    )
      error = tr("請使用 YYYY-MM-DD 格式輸入有效日期。");
    else if (
      (props.min && value < props.min) ||
      (props.max && value > props.max)
    )
      error = tr("請選擇允許範圍內的日期。");
  }
  textInput.value?.setCustomValidity(error);
  return { value, valid: !error };
}
function onInput(event) {
  draft.value = event.target.value;
  const { value, valid } = validate();
  if (valid) emit("update:modelValue", value);
}
function onPick(event) {
  draft.value = event.target.value;
  validate();
  emit("update:modelValue", draft.value);
}
function openCalendar() {
  if (picker.value?.showPicker) picker.value.showPicker();
  else {
    picker.value?.focus();
    picker.value?.click();
  }
}
watch([() => props.min, () => props.max, i18n.global.locale], validate);
</script>

<template>
  <span class="relative mt-2 block">
    <input
      ref="textInput"
      v-bind="$attrs"
      :value="draft"
      type="text"
      :required="required"
      :placeholder="placeholder"
      autocomplete="off"
      maxlength="10"
      class="w-full pr-11"
      @input="onInput"
      @blur="validate"
    />
    <input
      ref="picker"
      type="date"
      :value="modelValue"
      :min="min"
      :max="max"
      tabindex="-1"
      aria-hidden="true"
      class="pointer-events-none absolute bottom-0 right-0 h-px w-px opacity-0"
      @change="onPick"
    />
    <button
      type="button"
      :aria-label="tr('開啟日曆')"
      :title="tr('開啟日曆')"
      class="absolute inset-y-0 right-0 flex w-10 items-center justify-center rounded-r-lg text-ink hover:bg-soft"
      @click.prevent="openCalendar"
    >
      <svg
        width="16"
        height="16"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="1.8"
        aria-hidden="true"
      >
        <rect x="3" y="5" width="18" height="16" rx="2" />
        <path d="M16 3v4M8 3v4M3 11h18" />
      </svg>
    </button>
  </span>
</template>
