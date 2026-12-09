/**
 * Rysowanie na klatkach nagrania (Trening → Wideo): podgląd w trakcie analizy, zdjęcia z dołu
 * powtórzeń i ścieżka sztangi. Sama prezentacja; pomiary liczy serwer (`core/technique.py`).
 */
import type { TechniqueLift } from "../../lib/api";
import { cropBox, type PoseRow } from "../../lib/pose";

// Kości w kolejności stawów z `lib/pose.ts` (0 lewy bark … 11 prawa kostka).
const BONES = [
  [0, 1], [0, 2], [2, 4], [1, 3], [3, 5], [0, 6], [1, 7], [6, 7], [6, 8], [8, 10], [7, 9], [9, 11],
];
const SIDE = {
  left: { shoulder: 0, elbow: 2, wrist: 4, hip: 6, knee: 8, ankle: 10 },
  right: { shoulder: 1, elbow: 3, wrist: 5, hip: 7, knee: 9, ankle: 11 },
};
// Kolory na zdjęciu, nie z motywu: muszą być czytelne na każdym nagraniu.
const BONE_COLOR = "#f0efe9";
const JOINT_COLOR = "#e8b830";
const PATH_COLOR = "#e8b830";
const START_COLOR = "#f0efe9";
const PREVIEW_MAX_PX = 720;
// Dziura w ścieżce dłuższa niż tyle sekund (model zgubił ręce) przerywa linię.
const PATH_GAP_S = 0.3;

type XY = [number, number];
/** Punkt ścieżki sztangi: [sekunda, x, y], x i y od 0 do 1 jak w kadrze. */
export type PathPoint = [number, number, number];

function at(row: PoseRow, i: number, width: number, height: number): XY | null {
  const p = row.p[i];
  return p && p[2] >= 0.5 ? [p[0] * width, p[1] * height] : null;
}

function skeleton(ctx: CanvasRenderingContext2D, row: PoseRow, width: number, height: number, unit: number) {
  ctx.lineWidth = unit;
  ctx.lineCap = "round";
  ctx.strokeStyle = BONE_COLOR;
  for (const [a, b] of BONES) {
    const pa = at(row, a, width, height);
    const pb = at(row, b, width, height);
    if (!pa || !pb) continue;
    ctx.beginPath();
    ctx.moveTo(...pa);
    ctx.lineTo(...pb);
    ctx.stroke();
  }
  ctx.fillStyle = JOINT_COLOR;
  for (let i = 0; i < row.p.length; i++) {
    const p = at(row, i, width, height);
    if (!p) continue;
    ctx.beginPath();
    ctx.arc(p[0], p[1], unit * 1.6, 0, Math.PI * 2);
    ctx.fill();
  }
}

/**
 * Środek widocznych nadgarstków na klatce, tylko do śladu na podglądzie w trakcie skanu.
 * Ścieżkę w wyniku rysujemy z punktów od serwera (wygładzonych).
 */
export function wristPoint(row: PoseRow): PathPoint | null {
  const seen = [row.p[4], row.p[5]].filter((p): p is [number, number, number] => !!p && p[2] >= 0.5);
  if (!seen.length) return null;
  const mean = (k: 0 | 1) => seen.reduce((sum, p) => sum + p[k], 0) / seen.length;
  return [row.t, mean(0), mean(1)];
}

function pathLine(ctx: CanvasRenderingContext2D, path: PathPoint[], width: number, height: number, unit: number) {
  if (path.length < 2) return;
  ctx.save();
  ctx.lineWidth = unit;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.strokeStyle = PATH_COLOR;
  ctx.beginPath();
  path.forEach(([t, x, y], i) => {
    const jump = i === 0 || t - path[i - 1][0] > PATH_GAP_S;
    if (jump) ctx.moveTo(x * width, y * height);
    else ctx.lineTo(x * width, y * height);
  });
  ctx.stroke();
  ctx.restore();
}

/** Podgląd w trakcie analizy: bieżąca klatka, wykryty szkielet i dotychczasowy ślad sztangi. */
export function drawPreview(
  target: HTMLCanvasElement | null,
  video: HTMLVideoElement,
  row?: PoseRow,
  trail?: PathPoint[],
) {
  const ctx = target?.getContext("2d");
  if (!target || !ctx || !video.videoWidth) return;
  const scale = Math.min(1, PREVIEW_MAX_PX / Math.max(video.videoWidth, video.videoHeight));
  const width = Math.round(video.videoWidth * scale);
  const height = Math.round(video.videoHeight * scale);
  if (target.width !== width) target.width = width;
  if (target.height !== height) target.height = height;
  ctx.drawImage(video, 0, 0, width, height);
  const unit = Math.max(2, width / 180);
  if (trail) pathLine(ctx, trail, width, height, unit * 1.2);
  if (row) skeleton(ctx, row, width, height, unit);
}

/**
 * Ścieżka sztangi z całej serii na klatce nagrania. Przerywana pionowa linia biegnie od
 * pierwszego punktu: odchylenie ścieżki od niej to sztanga uciekająca do przodu albo do tyłu.
 */
export function capturePath(video: HTMLVideoElement, path: PathPoint[], outPx = 360): string | null {
  if (path.length < 2 || !video.videoWidth) return null;
  const scale = outPx / Math.max(video.videoWidth, video.videoHeight);
  const width = Math.round(video.videoWidth * scale);
  const height = Math.round(video.videoHeight * scale);
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;
  ctx.drawImage(video, 0, 0, width, height);
  // Przyciemnienie, żeby linia była czytelna na jasnym tle sali.
  ctx.fillStyle = "rgba(0, 0, 0, 0.35)";
  ctx.fillRect(0, 0, width, height);
  const unit = Math.max(2, width / 120);
  const [, x0, y0] = path[0];
  ctx.save();
  ctx.strokeStyle = START_COLOR;
  ctx.globalAlpha = 0.7;
  ctx.lineWidth = unit / 2;
  ctx.setLineDash([unit * 2, unit * 2]);
  ctx.beginPath();
  ctx.moveTo(x0 * width, 0);
  ctx.lineTo(x0 * width, height);
  ctx.stroke();
  ctx.restore();
  pathLine(ctx, path, width, height, unit);
  ctx.fillStyle = START_COLOR;
  ctx.beginPath();
  ctx.arc(x0 * width, y0 * height, unit * 1.4, 0, Math.PI * 2);
  ctx.fill();
  return canvas.toDataURL("image/jpeg", 0.8);
}

/**
 * Zdjęcie z dołu powtórzenia (martwy: z oderwania od podłogi): wycinek wokół bioder i kolan
 * (przysiad, martwy) albo rąk (ława), przy przysiadzie przerywana linia na wysokości kolana.
 * Zwraca obrazek JPEG jako adres danych. Miniatury do zapisu są mniejsze i mocniej ściśnięte.
 */
export function captureStill(
  video: HTMLVideoElement,
  row: PoseRow,
  lift: TechniqueLift,
  side: string | null,
  outPx = 240,
  quality = 0.8,
): string | null {
  const width = video.videoWidth;
  const height = video.videoHeight;
  const canvas = document.createElement("canvas");
  canvas.width = outPx;
  canvas.height = outPx;
  const ctx = canvas.getContext("2d");
  if (!ctx || !width) return null;
  const s = SIDE[side === "right" ? "right" : "left"];
  const wanted = lift === "bench" ? [0, 1, 2, 3, 4, 5] : [s.shoulder, s.hip, s.knee, s.ankle];
  const points = wanted.map((i) => at(row, i, width, height)).filter((p): p is XY => p !== null);
  const box = cropBox(points, width, height);
  const k = outPx / box.size;
  ctx.drawImage(video, box.x, box.y, box.size, box.size, 0, 0, outPx, outPx);
  ctx.setTransform(k, 0, 0, k, -box.x * k, -box.y * k);
  const unit = 2.5 / k;
  const knee = lift === "squat" ? at(row, s.knee, width, height) : null;
  if (knee) {
    ctx.save();
    ctx.strokeStyle = JOINT_COLOR;
    ctx.lineWidth = unit;
    ctx.setLineDash([6 / k, 5 / k]);
    ctx.beginPath();
    ctx.moveTo(box.x, knee[1]);
    ctx.lineTo(box.x + box.size, knee[1]);
    ctx.stroke();
    ctx.restore();
  }
  skeleton(ctx, row, width, height, unit);
  return canvas.toDataURL("image/jpeg", quality);
}
