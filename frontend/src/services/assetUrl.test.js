import { afterEach, expect, it, vi } from "vitest";
import { assetUrl } from "./assetUrl";
afterEach(() => vi.unstubAllEnvs());
it("resolves public assets under the repository path without duplicating the prefix", () => {
  vi.stubEnv("BASE_URL", "/TripSeek-AI-Travel/");
  expect(assetUrl("/images/ai-logo.png")).toBe(
    "/TripSeek-AI-Travel/images/ai-logo.png",
  );
  expect(assetUrl("/TripSeek-AI-Travel/images/ai-logo.png")).toBe(
    "/TripSeek-AI-Travel/images/ai-logo.png",
  );
  expect(assetUrl("https://example.com/photo.jpg")).toBe(
    "https://example.com/photo.jpg",
  );
  expect(assetUrl("//example.com/photo.jpg")).toBe("//example.com/photo.jpg");
  expect(assetUrl(undefined)).toBeUndefined();
});
it("preserves local development URLs", () => {
  vi.stubEnv("BASE_URL", "/");
  expect(assetUrl("/images/seoul.jpg")).toBe("/images/seoul.jpg");
});
