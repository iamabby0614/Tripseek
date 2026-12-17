import { afterEach, expect, it, vi } from "vitest";
import { effectScope, nextTick, reactive } from "vue";
import { useImageFallback } from "./imageFallback";

let scope;
afterEach(() => {
  scope?.stop();
  vi.unstubAllEnvs();
});
function setup(values) {
  const props = reactive(values);
  scope = effectScope();
  return { props, ...scope.run(() => useImageFallback(props)) };
}
it("resolves saved local photos and stops retrying the same fallback on GitHub Pages", () => {
  vi.stubEnv("BASE_URL", "/TripSeek-AI-Travel/");
  const state = setup({ src: "", fallbackSrc: "/images/seoul.jpg" });
  expect(state.imageSrc.value).toBe("/TripSeek-AI-Travel/images/seoul.jpg");
  state.retryImage();
  expect(state.failed.value).toBe(true);
});
it("switches to an alternative on error and stops retrying after both URLs fail", () => {
  const state = setup({ src: "primary.jpg", fallbackSrc: "fallback.jpg" });
  expect(state.imageSrc.value).toBe("primary.jpg");
  state.retryImage();
  expect(state.imageSrc.value).toBe("fallback.jpg");
  expect(state.failed.value).toBe(false);
  state.retryImage();
  expect(state.failed.value).toBe(true);
  state.retryImage();
  expect(state.imageSrc.value).toBe("fallback.jpg");
});
it("uses the alternative when an older saved trip has an empty primary URL", () => {
  const state = setup({ src: "", fallbackSrc: "fallback.jpg" });
  expect(state.imageSrc.value).toBe("fallback.jpg");
  state.retryImage();
  expect(state.failed.value).toBe(true);
});
it("resets failure and retry state when the displayed destination changes", async () => {
  const state = setup({ src: "broken.jpg", fallbackSrc: "old-fallback.jpg" });
  state.retryImage();
  state.retryImage();
  expect(state.failed.value).toBe(true);
  state.props.src = "new.jpg";
  state.props.fallbackSrc = "new-fallback.jpg";
  await nextTick();
  expect(state.failed.value).toBe(false);
  expect(state.imageSrc.value).toBe("new.jpg");
  state.retryImage();
  expect(state.imageSrc.value).toBe("new-fallback.jpg");
});
