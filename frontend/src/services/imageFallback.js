import { computed, ref, watch } from "vue";
import { assetUrl } from "./assetUrl";

export function useImageFallback(props) {
  const failed = ref(false),
    fallback = ref(false);
  const imageSrc = computed(() =>
    assetUrl(
      fallback.value ? props.fallbackSrc : props.src || props.fallbackSrc,
    ),
  );
  watch(
    () => [props.src, props.fallbackSrc],
    () => {
      failed.value = false;
      fallback.value = false;
    },
  );
  function retryImage() {
    if (props.fallbackSrc && imageSrc.value !== assetUrl(props.fallbackSrc))
      fallback.value = true;
    else failed.value = true;
  }
  return { failed, imageSrc, retryImage };
}
