import { beforeEach, afterEach, expect, it, vi } from "vitest";
import catalog from "../../../shared/explore.json";
import selection from "../../../shared/popular_countries.json";
import details from "../../../shared/destination_details.json";
import photos from "../../../shared/attraction_photos.json";
import mainPhotos from "../../../shared/destination_photos.json";
const copy = (value) => JSON.parse(JSON.stringify(value));
function bundle() {
  return copy({
    catalog,
    selection,
    details,
    photos,
    destination_photos: mainPhotos,
    update_status: { state: "up_to_date", checked_at: null },
  });
}
function newer() {
  const b = bundle();
  b.selection.year = 2025;
  const d = {
    ...b.catalog[0],
    id: 10001,
    flag: "XX",
    country: "測試國家",
    country_en: "Example country",
    city: "測試城市",
    city_en: "Example city",
  };
  b.catalog.push(d);
  b.selection.destinations[0].destination_id = d.id;
  b.details[d.id] = copy(b.details[1]);
  b.destination_photos[d.id] = copy(b.destination_photos[1]);
  for (let i = 0; i < 8; i++)
    b.photos[`${d.id}-${i}`] = copy(b.photos[`1-${i}`]);
  return b;
}
beforeEach(() => {
  vi.resetModules();
});
afterEach(() => vi.unstubAllGlobals());
it("publishes a new country, all eight cards, photos and bilingual names together", async () => {
  const module = await import("./destinationCatalog");
  module.applyCatalog(newer(), { persist: false });
  expect(module.popularitySource.year).toBe(2025);
  expect(module.recommendedCatalog).toHaveLength(30);
  expect(module.recommendedCatalog[0].country).toBe("測試國家");
  const { destinationHighlights } = await import("./destinationHighlights");
  expect(destinationHighlights(10001, "en").attractions).toHaveLength(8);
  expect(module.attractionPhotos["10001-7"].license).toBeTruthy();
  const { i18n, translate } = await import("../i18n");
  i18n.global.locale.value = "en";
  expect(translate("測試國家")).toBe("Example country");
  expect(module.allCatalog.find((d) => d.id === 5).country).toBe("新加坡");
});
it("rejects incomplete content without changing any currently displayed registry", async () => {
  const module = await import("./destinationCatalog");
  const broken = newer();
  delete broken.photos["10001-7"];
  expect(() => module.applyCatalog(broken)).toThrow("Incomplete attraction");
  expect(module.popularitySource.year).toBe(2024);
  expect(module.allCatalog.some((d) => d.id === 10001)).toBe(false);
  expect(module.attractionDetails[10001]).toBeUndefined();
});
it("restores the last valid browser snapshot when the backend is unavailable", async () => {
  vi.stubGlobal("localStorage", {
    getItem: () => JSON.stringify(newer()),
    setItem: vi.fn(),
  });
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(Error("offline")));
  const module = await import("./destinationCatalog");
  expect(await module.refreshCatalog()).toBe(false);
  expect(module.popularitySource.year).toBe(2025);
  expect(module.catalogUpdate.state).toBe("offline");
});
it("deduplicates catalog requests and never queries a paid search endpoint", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({ ok: true, json: async () => bundle() }),
  );
  const module = await import("./destinationCatalog");
  await Promise.all([module.refreshCatalog(), module.refreshCatalog()]);
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(fetch.mock.calls[0][0]).toBe("/api/catalog");
});
