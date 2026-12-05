export const clamp = (n, min, max) => Math.max(min, Math.min(max, n));

export function containSize(frameWidth, frameHeight, imageWidth, imageHeight) {
  const scale = Math.min(frameWidth / imageWidth, frameHeight / imageHeight);
  return {width: imageWidth * scale, height: imageHeight * scale};
}

export function gestureDistance(a, b) {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

export function gestureCenter(a, b) {
  return {x: (a.x + b.x) / 2, y: (a.y + b.y) / 2};
}

export function zoomAt(previous, nextScale, anchor, displacement = {x: 0, y: 0}) {
  const ratio = nextScale / previous.scale;
  return {
    scale: nextScale,
    x: anchor.x - (anchor.x - previous.x) * ratio + displacement.x,
    y: anchor.y - (anchor.y - previous.y) * ratio + displacement.y,
  };
}

export function boundView(view, frame, media) {
  if (view.scale <= 1) return {scale: 1, x: 0, y: 0};
  const scaled = containSize(frame.width, frame.height, media.width, media.height);
  const limitX = Math.max(0, (scaled.width * view.scale - frame.width) / 2);
  const limitY = Math.max(0, (scaled.height * view.scale - frame.height) / 2);
  return {scale: view.scale, x: clamp(view.x, -limitX, limitX), y: clamp(view.y, -limitY, limitY)};
}
