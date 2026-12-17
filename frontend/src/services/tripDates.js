function parse(value) {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value))
    throw Error("請提供有效的出發與回程日期。");
  const time = Date.parse(value + "T00:00:00Z");
  if (
    !Number.isFinite(time) ||
    new Date(time).toISOString().slice(0, 10) !== value
  )
    throw Error("請提供有效的出發與回程日期。");
  return time;
}
export function daysBetween(start, end) {
  const days = (parse(end) - parse(start)) / 86400000 + 1;
  if (days < 2) throw Error("回程日期須晚於出發日期。");
  if (days > 60) throw Error("旅行日期範圍須為 2 至 60 天。");
  return days;
}
