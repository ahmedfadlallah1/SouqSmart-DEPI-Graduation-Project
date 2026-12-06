export const SOUQI_IDLE_MS = 520;

export function souqiScrollStep(previous, next) {
  const distance = Math.abs(next.y - previous.y);
  const elapsed = Math.max(8, next.time - previous.time);
  return {moved: distance >= 1, fast: distance >= 96 || (distance >= 10 && distance / elapsed >= 0.8)};
}
