import { expect, it } from "vitest";
import { daysBetween } from "./tripDates";
it("counts both departure and return days across months and leap years", () => {
  expect(daysBetween("2027-01-09", "2027-01-13")).toBe(5);
  expect(daysBetween("2028-02-28", "2028-03-01")).toBe(3);
  expect(daysBetween("2027-12-30", "2028-01-02")).toBe(4);
});
it("rejects impossible, reversed, same-day, and excessive date ranges", () => {
  for (const [start, end] of [
    ["2027-02-29", "2027-03-03"],
    ["", "2027-01-03"],
    ["2027-01-03", "2027-01-02"],
    ["2027-01-03", "2027-01-03"],
    ["2027-01-01", "2027-04-01"],
  ])
    expect(() => daysBetween(start, end)).toThrow();
});
