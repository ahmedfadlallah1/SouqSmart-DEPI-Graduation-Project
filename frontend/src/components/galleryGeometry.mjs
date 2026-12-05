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


export function hoverLens(frame, pixels, pointer) {
  if (![frame.width, frame.height, pixels.width, pixels.height].every(n => Number.isFinite(n) && n > 0))
    return null;
  const image = containSize(frame.width, frame.height, pixels.width, pixels.height);
  const left = (frame.width - image.width) / 2;
  const top = (frame.height - image.height) / 2;
  const size = Math.min(150, image.width * 0.6, image.height * 0.65);
  // Allow optical-style scaling even when the only approved asset is a small preview.
  const scale = Math.min(2.5, Math.max(1.5, pixels.width / image.width));
  const imageWidth = image.width * scale;
  const imageHeight = image.height * scale;
  return {
    size,
    x: clamp(pointer.x - size / 2, 0, frame.width - size),
    y: clamp(pointer.y - size / 2, 0, frame.height - size),
    imageWidth, imageHeight,
    bgX: clamp((pointer.x - left) * scale - size / 2, 0, imageWidth - size),
    bgY: clamp((pointer.y - top) * scale - size / 2, 0, imageHeight - size),
  };
}
