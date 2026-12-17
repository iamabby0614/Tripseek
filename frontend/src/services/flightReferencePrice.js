// Read the round-trip airfare only; total/local spending is not a ticket price.
export function flightReferencePrice(trip) {
  const labeledDemo = trip?.is_demo === true && trip?.source === "demo-catalog";
  if (
    ((trip?.is_demo || trip?.demo) && !labeledDemo) ||
    (trip?.currency && trip.currency !== "TWD")
  )
    return null;
  const price =
    trip?.cost?.flight ??
    trip?.flight ??
    (trip?.currency === "TWD" ? trip.price : null);
  return typeof price === "number" &&
    Number.isFinite(price) &&
    price > 0 &&
    price <= Number.MAX_SAFE_INTEGER
    ? Math.ceil(price)
    : null;
}
