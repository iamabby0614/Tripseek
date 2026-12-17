<script setup>
import { translate as tr } from "../i18n";
import { useImageFallback } from "../services/imageFallback";
const props = defineProps({
  src: String,
  fallbackSrc: String,
  alt: String,
  flag: String,
});
const { failed, imageSrc, retryImage } = useImageFallback(props);
</script>
<template>
  <div class="overflow-hidden bg-gradient-to-br from-soft to-page">
    <img
      v-if="imageSrc && !failed"
      :key="imageSrc"
      :src="imageSrc"
      :alt="tr(alt)"
      loading="lazy"
      decoding="async"
      class="h-full w-full object-cover"
      @error="retryImage"
    />
    <div
      v-else
      class="flex h-full flex-col items-center justify-center gap-2 p-4 text-center text-ink"
      role="img"
      :aria-label="tr(alt)"
    >
      <span class="text-4xl" aria-hidden="true">{{ tr(flag || "✈️") }}</span
      ><span class="text-sm font-bold">{{ tr(alt) }}</span
      ><span v-if="failed" class="text-xs text-muted">
        {{ tr("照片暫時無法載入") }}
      </span>
    </div>
  </div>
</template>
