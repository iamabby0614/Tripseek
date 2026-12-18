import { apiUrl } from "./apiUrl";
import { reactive } from "vue";
import { registerTranslations } from "../i18n";
import catalog from "../../../shared/explore.json";
import selection from "../../../shared/popular_countries.json";
import details from "../../../shared/destination_details.json";
import mainPhotos from "../../../shared/destination_photos.json";

export const allCatalog = reactive([...catalog]);
export const attractionDetails = reactive({ ...details });
export const attractionPhotos = reactive({});
export const destinationPhotos = reactive({ ...mainPhotos });
export const popularitySource = reactive({ ...selection });
export const catalogUpdate = reactive({ state: "idle", checked_at: null });
export const recommendedCatalog = reactive([]);
let photoLoad;
export function loadAttractionPhotos() {
  if (!photoLoad)
    photoLoad = import("../../../shared/attraction_photos.json").then(
      ({ default: seed }) => {
        for (const [key, photo] of Object.entries(seed))
          if (!attractionPhotos[key]) attractionPhotos[key] = photo;
      },
    );
  return photoLoad;
}
const storageKey = "tripseek-annual-catalog-v1";
function ranks(data) {
  const byId = new Map(data.catalog.map((d) => [d.id, d]));
  return data.selection.destinations.map((r) => ({
    ...byId.get(r.destination_id),
    popularity_rank: r.country_rank,
    ranking_year: data.selection.year,
  }));
}
recommendedCatalog.push(...ranks({ catalog, selection }));
const https = (value) =>
  typeof value === "string" && /^https:\/\/[^/\s]+\//.test(value);
export function applyCatalog(data, { persist = true } = {}) {
  // Validate the complete response BEFORE mutating any reactive registry.
  if (
    !Number.isInteger(data?.selection?.year) ||
    data.selection.year < popularitySource.year ||
    data.selection.year >= new Date().getFullYear()
  )
    throw Error("Invalid catalog year");
  const rows = data.selection.destinations;
  if (
    !Array.isArray(rows) ||
    rows.length !== 30 ||
    new Set(rows.map((r) => r.destination_id)).size !== 30 ||
    rows.some((r, i) => r.country_rank !== i + 1) ||
    !https(data.selection.source_url)
  )
    throw Error("Invalid annual ranking");
  const active = ranks(data);
  if (new Set(active.map((d) => d.flag)).size !== 30)
    throw Error("Duplicate country");
  for (const d of active) {
    const items = data.details?.[d.id];
    if (
      !d.country ||
      !d.city ||
      !d.image ||
      !Array.isArray(items) ||
      items.length !== 8
    )
      throw Error("Incomplete destination");
    for (const [index, a] of items.entries()) {
      const photo = data.photos?.[`${d.id}-${index}`];
      if (
        !a.name ||
        !a.name_en ||
        !a.description ||
        !a.description_en ||
        !https(a.url) ||
        !https(photo?.image) ||
        !https(photo?.source) ||
        !photo?.license
      )
        throw Error("Incomplete attraction");
    }
    if (
      !https(data.destination_photos?.[d.id]?.image) ||
      !https(data.destination_photos?.[d.id]?.backup?.image)
    )
      throw Error("Missing destination image");
  }
  const translations = {};
  for (const d of data.catalog)
    for (const k of ["country", "city", "tagline"])
      if (d[k] && d[k + "_en"]) translations[d[k]] = d[k + "_en"];
  registerTranslations(translations);
  Object.assign(attractionDetails, data.details);
  Object.assign(attractionPhotos, data.photos);
  Object.assign(destinationPhotos, data.destination_photos);
  allCatalog.splice(0, allCatalog.length, ...data.catalog);
  Object.keys(popularitySource).forEach((k) => delete popularitySource[k]);
  Object.assign(popularitySource, data.selection);
  recommendedCatalog.splice(0, recommendedCatalog.length, ...active);
  Object.assign(
    catalogUpdate,
    data.update_status || { state: "idle", checked_at: null },
  );
  if (persist)
    try {
      localStorage.setItem(storageKey, JSON.stringify(data));
    } catch {
      /* storage is optional */
    }
}
let inflight,
  lastCheck = 0,
  restored = false;
export function refreshCatalog() {
  if (!restored) {
    restored = true;
    try {
      const cached = JSON.parse(localStorage.getItem(storageKey) || "null");
      if (cached) applyCatalog(cached, { persist: false });
    } catch {
      /* preserve bundled catalog */
    }
  }
  if (inflight) return inflight;
  if (Date.now() - lastCheck < 60000) return Promise.resolve(false);
  lastCheck = Date.now();
  inflight = (async () => {
    const controller = new AbortController(),
      timer = setTimeout(() => controller.abort(), 7000);
    try {
      const response = await fetch(apiUrl("/catalog"), {
        signal: controller.signal,
      });
      if (!response.ok) throw Error("Catalog unavailable");
      applyCatalog(await response.json());
      return true;
    } catch {
      catalogUpdate.state = "offline";
      return false;
    } finally {
      clearTimeout(timer);
      inflight = null;
    }
  })();
  return inflight;
}
