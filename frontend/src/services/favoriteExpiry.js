// Calendar dates use the browser's local day, matching the date inputs.
export function favoriteExpired(trip, now = new Date()) {
  const match = String(trip?.date || "").match(/^(\d{4})-(\d{2})-(\d{2})\b/);
  if (!match) return false;
  const departure = new Date(
    Number(match[1]),
    Number(match[2]) - 1,
    Number(match[3]),
  );
  if (
    departure.getFullYear() !== Number(match[1]) ||
    departure.getMonth() + 1 !== Number(match[2]) ||
    departure.getDate() !== Number(match[3])
  )
    return false;
  return departure < new Date(now.getFullYear(), now.getMonth(), now.getDate());
}
