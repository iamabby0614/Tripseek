import { expect, it } from "vitest";
import { flightReferencePrice } from "./flightReferencePrice";
it("selects round-trip airfare instead of the complete travel budget", () => {
  expect(
    flightReferencePrice({
      cost: { flight: 8000, local_total: 22000, total: 30000 },
    }),
  ).toBe(8000);
  expect(flightReferencePrice({ flight: 9000, total: 35000 })).toBe(9000);
  expect(flightReferencePrice({ price: 7000, currency: "TWD" })).toBe(7000);
});
it("keeps unknown, invalid, non-TWD and demo prices out of the reference fare", () => {
  for (const trip of [
    {},
    { cost: { total: 30000, local_total: 22000 } },
    { price: 100, currency: "USD" },
    { is_demo: true, price: 8000, currency: "TWD" },
    { cost: { flight: NaN } },
    { cost: { flight: 0 } },
    { cost: { flight: "8000" } },
  ])
    expect(flightReferencePrice(trip)).toBeNull();
});
it("allows only explicitly labeled portfolio example fares", () => {
  expect(
    flightReferencePrice({
      price: 9800,
      currency: "TWD",
      is_demo: true,
      source: "demo-catalog",
    }),
  ).toBe(9800);
});
