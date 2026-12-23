// Фото достижений и аватарки: уменьшаем в браузере. Новый JPEG не хранит место и время съёмки из исходника.

const MAX_SIDE = 1600;
export const MAX_ZOOM = 4;

/** Размер, в который снимок впишется целиком. Маленькие не растягиваем. */
export function fit(width: number, height: number, max = MAX_SIDE): [number, number] {
  const k = Math.min(1, max / Math.max(width, height));
  return [Math.max(1, Math.round(width * k)), Math.max(1, Math.round(height * k))];
}

/** Квадрат снимка вокруг точки x, y. За край не выходит. */
export function crop(width: number, height: number, zoom: number, x: number, y: number) {
  const side = Math.min(width, height) / zoom;
  const inside = (center: number, size: number) => Math.min(size - side, Math.max(0, center - side / 2));
  return { left: inside(x, width), top: inside(y, height), side };
}

/** Уменьшенный снимок. null — браузер не смог прочитать картинку (например, HEIC в Chrome). */
export async function readPhoto(file: Blob): Promise<HTMLCanvasElement | null> {
  try {
    const image = await createImageBitmap(file, { imageOrientation: "from-image" });
    const [width, height] = fit(image.width, image.height);
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    if (!ctx) return null;
    ctx.fillStyle = "#fff"; // прозрачный PNG в JPEG иначе станет чёрным
    ctx.fillRect(0, 0, width, height);
    ctx.drawImage(image, 0, 0, width, height);
    image.close();
    return canvas;
  } catch {
    return null;
  }
}

export function saveJpeg(canvas: HTMLCanvasElement): Promise<Blob | null> {
  return new Promise((done) => canvas.toBlob(done, "image/jpeg", 0.85));
}

export async function toJpeg(file: Blob): Promise<Blob | null> {
  const canvas = await readPhoto(file);
  return canvas && saveJpeg(canvas);
}
