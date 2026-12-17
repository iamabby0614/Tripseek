import { expect, it } from "vitest";
import {
  attractionIntroduction,
  attractionIntroductions,
  loadAttractionIntroductions,
} from "./attractionIntroductions";
const files = import.meta.glob(
  "../../../shared/attraction_descriptions/*.json",
  { eager: true, import: "default" },
);
it("provides longer bilingual introductions without truncating paragraphs", () => {
  for (const [name_en, versions] of Object.entries(attractionIntroductions)) {
    expect(attractionIntroduction({ name_en }, "zh-TW")).toBe(versions[0]);
    expect(versions[0].length).toBeGreaterThan(100);
    expect(attractionIntroduction({ name_en }, "en")).toBe(versions[1]);
    expect(versions[1]).not.toMatch(/[\u3400-\u9fff]/);
  }
});
it("supports richer source content and keeps complete introductions for other destinations", () => {
  const place = {
    name_en: "New sight",
    description: "Original complete introduction.",
    description_long: "More detailed Chinese content.",
    description_long_en: "More detailed English content.",
  };
  expect(attractionIntroduction(place)).toBe(place.description_long);
  expect(attractionIntroduction(place, "en")).toBe(place.description_long_en);
  expect(attractionIntroduction({ description: place.description }, "en")).toBe(
    place.description,
  );
});
it("has complete longer bilingual content for all 37 destinations and 296 attractions", () => {
  expect(Object.keys(files)).toHaveLength(37);
  const records = Object.values(files).flatMap((file) => Object.values(file));
  expect(records).toHaveLength(296);
  for (const record of records) {
    expect(record.zh.length).toBeGreaterThanOrEqual(140);
    expect(record.en.length).toBeGreaterThan(100);
    expect(record.source_zh).toMatch(/^https:\/\//);
    expect(record.source_en).toMatch(/^https:\/\//);
    expect(record.license_url).toContain("creativecommons.org");
    expect(record.zh).not.toMatch(/\{\{|<ref|\[\[|may refer to/i);
  }
});
it("loads longer content only for the requested destination", async () => {
  await loadAttractionIntroductions(11);
  const place = {
    introduction_key: "11-0",
    name_en: "Eiffel Tower",
    description: "Short summary.",
  };
  expect(attractionIntroduction(place).length).toBeGreaterThan(200);
  await expect(loadAttractionIntroductions(999999)).resolves.toBeUndefined();
});
