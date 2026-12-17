import { recommendedCatalog as catalog } from "./destinationCatalog";
import { destinationHighlights } from "./destinationHighlights";

const themes = [
  {
    zh: "美食",
    en: "Food",
    ids: [1, 2, 3, 5, 6, 7, 9, 18, 19, 25, 26, 28, 29, 30, 31, 33, 35, 37],
  },
  { zh: "自然", en: "Nature", ids: [4, 8, 10, 14, 16, 21, 24, 34, 36] },
  { zh: "海灘", en: "Beaches", ids: [4, 8, 10, 13, 16, 24, 36] },
  {
    zh: "文化",
    en: "Culture",
    ids: [
      1, 2, 3, 7, 11, 12, 15, 17, 18, 19, 20, 22, 23, 25, 26, 28, 29, 30, 31,
      32, 33, 34, 35, 36, 37,
    ],
  },
  {
    zh: "購物",
    en: "Shopping",
    ids: [1, 2, 3, 5, 9, 11, 12, 13, 27, 29, 30, 32, 34, 37],
  },
];
export function recommendDestinations(form) {
  const days = Number(form.days || 5);
  if (!Number.isInteger(days) || days < 1 || days > 60)
    throw Error("旅行天數須為 1 至 60 天。");
  const options = catalog
    .filter(
      (d) =>
        !form.country ||
        d.country === form.country ||
        d.region === form.country,
    )
    .map((d) => {
      const tags = themes
        .filter((t) => t.ids.includes(d.id) || d.themes?.includes(t.zh))
        .slice(0, 3)
        .map((t) => ({ zh: t.zh, en: t.en }));
      return {
        ...d,
        kind: "destination",
        days,
        date: form.start ? `${form.start} → ${form.end}` : "",
        themes: tags,
        highlights: destinationHighlights(d.id).places,
        source: "editorial-catalog",
      };
    });
  return {
    destinations: options.sort((a, b) => a.popularity_rank - b.popularity_rank),
    source: "editorial-catalog",
    partial: false,
    demo: false,
  };
}
