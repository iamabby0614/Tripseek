import { expect, it } from "vitest";
import { recommendDestinations } from "./recommendations";
import { destinationHighlights } from "./destinationHighlights";
import photos from "../../../shared/attraction_photos.json";
import destinationPhotos from "../../../shared/destination_photos.json";
import { recommendedCatalog, popularitySource } from "./destinationCatalog";
it("has bilingual highlights for every catalog destination and no ticket prices", () => {
  const result = recommendDestinations({ days: 5, country: "" });
  expect(result.destinations).toHaveLength(30);
  for (const d of result.destinations) {
    expect(d).not.toHaveProperty("price");
    expect(destinationHighlights(d.id).places).toHaveLength(3);
    expect(destinationHighlights(d.id, "en").places).toHaveLength(3);
  }
});
it("uses the published country selection before budget filtering, with visible provenance", () => {
  expect(recommendedCatalog.map((d) => d.popularity_rank)).toEqual(
    Array.from({ length: 30 }, (_, i) => i + 1),
  );
  expect(
    recommendDestinations({ days: 5 })
      .destinations.slice(0, 2)
      .map((d) => d.country),
  ).toEqual(["法國", "西班牙"]);
  expect(popularitySource.year).toBe(2024);
  expect(popularitySource.provisional).toBe(true);
  expect(popularitySource.source_url).toContain("czechtourism.cz");
  expect(recommendedCatalog.some((d) => d.country === "香港")).toBe(false);
});
it("has a primary image and a distinct licensed fallback for all 30 destinations", () => {
  for (const d of recommendDestinations({ days: 5 }).destinations) {
    expect(d.image).toBeTruthy();
    expect(
      d.image.startsWith("https://") || d.image.startsWith("/images/"),
    ).toBe(true);
    const photo = destinationPhotos[d.id];
    expect(photo.image).toMatch(/^https:\/\//);
    expect(photo.backup.image).toMatch(/^https:\/\//);
    expect(photo.backup.image).not.toBe(photo.image);
    expect(photo.license).toBeTruthy();
    expect(photo.backup.license).toBeTruthy();
  }
});
it("provides eight distinct bilingual introductions and safe external links for every destination", () => {
  for (const d of recommendDestinations({ days: 5 }).destinations) {
    for (const locale of ["zh-TW", "en"]) {
      const items = destinationHighlights(d.id, locale).attractions;
      expect(items).toHaveLength(8);
      expect(new Set(items.map((item) => item.name)).size).toBe(8);
      for (const [index, item] of items.entries()) {
        expect(item.name).toBeTruthy();
        expect(item.description.length).toBeGreaterThan(25);
        const link = new URL(item.url);
        expect(link.protocol).toBe("https:");
        expect(link.username).toBe("");
        const photo = photos[`${d.id}-${index}`];
        expect(new URL(photo.image).hostname).toMatch(/(^|\.)wikimedia\.org$/);
        expect(photo.source).toMatch(
          /^https:\/\/commons.wikimedia.org\/wiki\/File:/,
        );
        expect(photo.license).toBeTruthy();
      }
    }
  }
});
it("filters regions without claiming to use an LLM", () => {
  const result = recommendDestinations({ days: 5, country: "非洲" });
  expect(new Set(result.destinations.map((d) => d.id))).toEqual(
    new Set([15, 35]),
  );
  expect(result.source).toBe("editorial-catalog");
});
