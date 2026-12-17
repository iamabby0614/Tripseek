// Shared bilingual editorial/source content; no live opening-hours claims.
import { attractionDetails } from "./destinationCatalog";
const sources = {
  1: "https://osaka-info.jp/en/",
  2: "https://english.visitseoul.net/",
  5: "https://www.visitsingapore.com/",
  9: "https://www.discoverhongkong.com/eng/index.html",
};
export function destinationHighlights(id, locale = "zh-TW") {
  const attractions = (attractionDetails[id] || []).map((a) => ({
    ...a,
    name: locale === "en" ? a.name_en : a.name,
    description: locale === "en" ? a.description_en : a.description,
    official: !a.url.startsWith("https://en.wikipedia.org/"),
  }));
  return {
    places: attractions.slice(0, 3).map((a) => a.name),
    attractions,
    source:
      sources[id] || (attractions[0]?.official ? attractions[0].url : null),
  };
}
