/** Point d'un trait, en fraction de la largeur de la feuille ; `f` = épaisseur relative. */
export type InkPoint = { x: number; y: number; f: number };
export type Stroke = InkPoint[];

export const INKS = { black: "#14161c", blue: "#1b3a93" } as const;
export type Ink = keyof typeof INKS;
/** Épaisseurs, pour une feuille de 600 px de large. */
export const NIBS = { fine: 2.2, medium: 3.4, broad: 5 } as const;
export type Nib = keyof typeof NIBS;

const EXPORT_WIDTH = 900;
const EXPORT_HEIGHT = 420;

const middle = (a: InkPoint, b: InkPoint): InkPoint => ({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, f: (a.f + b.f) / 2 });

/** Trace l'encre : courbes lissées, plus fines quand la main va vite. */
export function drawStrokes(context: CanvasRenderingContext2D, strokes: Stroke[], width: number, nib: number, color: string) {
  const base = (nib / 600) * width;
  context.fillStyle = color;
  const dot = (x: number, y: number, f: number) => {
    context.beginPath();
    context.arc(x * width, y * width, Math.max(0.3, (base * f) / 2), 0, Math.PI * 2);
    context.fill();
  };
  for (const stroke of strokes) {
    if (!stroke.length) continue;
    dot(stroke[0].x, stroke[0].y, stroke[0].f);
    for (let i = 1; i < stroke.length; i++) {
      const start = i === 1 ? stroke[0] : middle(stroke[i - 2], stroke[i - 1]);
      const control = stroke[i - 1];
      const end = i === stroke.length - 1 ? stroke[i] : middle(stroke[i - 1], stroke[i]);
      const length = (Math.hypot(control.x - start.x, control.y - start.y) + Math.hypot(end.x - control.x, end.y - control.y)) * width;
      const steps = Math.max(1, Math.ceil(length / Math.max(0.6, base * 0.18)));
      for (let s = 1; s <= steps; s++) {
        const k = s / steps;
        const q = 1 - k;
        dot(
          q * q * start.x + 2 * q * k * control.x + k * k * end.x,
          q * q * start.y + 2 * q * k * control.y + k * k * end.y,
          start.f + (end.f - start.f) * k,
        );
      }
    }
  }
}

/** Ramène un tracé fait en plein écran dans la feuille normale, centré. */
export function fitStrokes(strokes: Stroke[], ratio: number): Stroke[] {
  const all = strokes.flat();
  if (!all.length) return strokes;
  const xs = all.map((p) => p.x);
  const ys = all.map((p) => p.y);
  const [left, right, top, bottom] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  if (left >= 0 && right <= 1 && top >= 0 && bottom <= ratio) return strokes;
  const scale = Math.min(1, 0.86 / Math.max(right - left, 0.01), (ratio * 0.8) / Math.max(bottom - top, 0.01));
  const dx = 0.5 - ((left + right) / 2) * scale;
  const dy = ratio / 2 - ((top + bottom) / 2) * scale;
  return strokes.map((stroke) => stroke.map((p) => ({ x: p.x * scale + dx, y: p.y * scale + dy, f: p.f * Math.max(scale, 0.85) })));
}

function sheet(width: number, height: number) {
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(width));
  canvas.height = Math.max(1, Math.round(height));
  const context = canvas.getContext("2d", { willReadFrequently: true });
  if (!context) throw new Error("canvas");
  return { canvas, context };
}

/** Coupe le vide autour de l'encre. `null` : rien d'écrit. */
function trim(canvas: HTMLCanvasElement): HTMLCanvasElement | null {
  const { width, height } = canvas;
  const { data } = canvas.getContext("2d", { willReadFrequently: true })!.getImageData(0, 0, width, height);
  // Une poussière isolée ne compte pas : il faut plusieurs points d'encre sur la ligne.
  const columns = new Uint32Array(width);
  const rows = new Uint32Array(height);
  for (let i = 3, at = 0; i < data.length; i += 4, at++) {
    if (data[i] > 60) {
      columns[at % width]++;
      rows[(at / width) | 0]++;
    }
  }
  const first = (list: Uint32Array) => list.findIndex((n) => n > 1);
  const last = (list: Uint32Array) => list.length - 1 - [...list].reverse().findIndex((n) => n > 1);
  if (first(columns) < 0 || first(rows) < 0) return null;
  const pad = 10;
  const x = Math.max(0, first(columns) - pad);
  const y = Math.max(0, first(rows) - pad);
  const w = Math.min(width, last(columns) + pad) - x;
  const h = Math.min(height, last(rows) + pad) - y;
  const scale = Math.min(1, EXPORT_WIDTH / w, EXPORT_HEIGHT / h);
  const out = sheet(w * scale, h * scale);
  out.context.imageSmoothingQuality = "high";
  out.context.drawImage(canvas, x, y, w, h, 0, 0, out.canvas.width, out.canvas.height);
  return out.canvas;
}

export function strokesImage(strokes: Stroke[], ratio: number, nib: Nib, ink: Ink): HTMLCanvasElement | null {
  if (!strokes.length) return null;
  const width = 1500;
  const { canvas, context } = sheet(width, width * ratio);
  drawStrokes(context, strokes, width, NIBS[nib], INKS[ink]);
  return trim(canvas);
}

/** Photo ou scan : le papier disparaît, l'encre reste, même avec une ombre sur la feuille. */
export function cleanPhoto(photo: ImageBitmap, strength: number, ink: Ink): HTMLCanvasElement | null {
  const scale = Math.min(1, 1400 / Math.max(photo.width, photo.height));
  const { canvas, context } = sheet(photo.width * scale, photo.height * scale);
  const { width, height } = canvas;
  context.drawImage(photo, 0, 0, width, height);
  const image = context.getImageData(0, 0, width, height);
  const data = image.data;
  let clear = 0;
  for (let i = 3; i < data.length; i += 4) if (data[i] < 200) clear++;
  const transparent = clear > (width * height) / 20;

  // Teinte locale du papier : maximum de clarté par case, puis agrandissement lissé.
  const cell = Math.max(12, Math.round(Math.max(width, height) / 28));
  const small = sheet(Math.ceil(width / cell), Math.ceil(height / cell));
  const paper = small.context.createImageData(small.canvas.width, small.canvas.height);
  const luma = (i: number) => 0.299 * data[i] + 0.587 * data[i + 1] + 0.114 * data[i + 2];
  for (let y = 0; y < height; y++)
    for (let x = 0; x < width; x++) {
      const at = (((y / cell) | 0) * small.canvas.width + ((x / cell) | 0)) * 4;
      const value = luma((y * width + x) * 4);
      if (value > paper.data[at]) paper.data[at] = value;
      paper.data[at + 3] = 255;
    }
  small.context.putImageData(paper, 0, 0);
  const wide = sheet(width, height);
  wide.context.imageSmoothingQuality = "high";
  wide.context.drawImage(small.canvas, 0, 0, width, height);
  const ground = wide.context.getImageData(0, 0, width, height).data;

  const [r, g, b] = [1, 3, 5].map((at) => parseInt(INKS[ink].slice(at, at + 2), 16));
  const high = 0.9 - strength * 0.4;
  const low = high - 0.22;
  for (let i = 0; i < data.length; i += 4) {
    let alpha = data[i + 3] / 255;
    if (!transparent) {
      const ratio = luma(i) / Math.max(40, ground[i]);
      const k = Math.min(1, Math.max(0, (high - ratio) / (high - low)));
      alpha = k * k * (3 - 2 * k);
    }
    data[i] = r;
    data[i + 1] = g;
    data[i + 2] = b;
    data[i + 3] = Math.round(alpha * 255);
  }
  context.putImageData(image, 0, 0);
  return trim(canvas);
}

