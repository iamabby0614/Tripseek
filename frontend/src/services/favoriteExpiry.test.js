import { expect, it } from "vitest";
import { favoriteExpired } from "./favoriteExpiry";

it("uses departure date and keeps today while rejecting malformed calendar dates", () => {
  const now = new Date(2026, 11, 2, 23, 59);
  expect(favoriteExpired({ date: "2026-12-01 → 2026-12-05" }, now)).toBe(true);
  expect(favoriteExpired({ date: "2026-12-02 → 2026-12-05" }, now)).toBe(false);
  expect(favoriteExpired({ date: "2026-12-03 → 2026-12-05" }, now)).toBe(false);
  expect(favoriteExpired({ date: "2026-02-30 → 2026-03-05" }, now)).toBe(false);
  expect(favoriteExpired({ date: "unknown" }, now)).toBe(false);
});
