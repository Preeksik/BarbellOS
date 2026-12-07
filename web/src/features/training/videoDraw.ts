/**
 * Rysowanie na klatkach nagrania (Trening → Wideo): podgląd w trakcie analizy i zdjęcia z dołu
 * powtórzeń. Sama prezentacja; pomiary liczy serwer (`core/technique.py`).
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
const PREVIEW_MAX_PX = 720;

type XY = [number, number];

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

/** Podgląd w trakcie analizy: bieżąca klatka i wykryty szkielet (bez skakania samego wideo). */
export function drawPreview(target: HTMLCanvasElement | null, video: HTMLVideoElement, row?: PoseRow) {
  const ctx = target?.getContext("2d");
  if (!target || !ctx || !video.videoWidth) return;
  const scale = Math.min(1, PREVIEW_MAX_PX / Math.max(video.videoWidth, video.videoHeight));
  const width = Math.round(video.videoWidth * scale);
  const height = Math.round(video.videoHeight * scale);
  if (target.width !== width) target.width = width;
  if (target.height !== height) target.height = height;
  ctx.drawImage(video, 0, 0, width, height);
  if (row) skeleton(ctx, row, width, height, Math.max(2, width / 180));
}

/**
 * Zdjęcie z dołu powtórzenia: wycinek wokół bioder i kolan (przysiad) albo rąk (ława),
 * przy przysiadzie przerywana linia na wysokości kolana. Zwraca obrazek JPEG jako adres danych.
 */
export function captureStill(
  video: HTMLVideoElement,
  row: PoseRow,
  lift: TechniqueLift,
  side: string | null,
  outPx = 240,
): string | null {
  const width = video.videoWidth;
  const height = video.videoHeight;
  const canvas = document.createElement("canvas");
  canvas.width = outPx;
  canvas.height = outPx;
  const ctx = canvas.getContext("2d");
  if (!ctx || !width) return null;
  const s = SIDE[side === "right" ? "right" : "left"];
  const wanted = lift === "squat" ? [s.shoulder, s.hip, s.knee, s.ankle] : [0, 1, 2, 3, 4, 5];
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
  return canvas.toDataURL("image/jpeg", 0.8);
}
