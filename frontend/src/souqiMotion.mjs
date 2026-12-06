export function souqiScrollTarget(delta, elapsedMs, narrow, atTop) {
  if (atTop || delta <= 0) return 0;
  const limit = narrow ? 14 : 28;
  return -Math.min(limit, delta * (16 / Math.max(8, elapsedMs)) * 0.42);
}

export function easeSouqiPosition(current, target, elapsedMs) {
  const next = current + (target - current) * (1 - Math.exp(-Math.min(Math.max(elapsedMs, 0), 32) / 100));
  return Math.abs(next - target) < 0.08 ? target : next;
}
