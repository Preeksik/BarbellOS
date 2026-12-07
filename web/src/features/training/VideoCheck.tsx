import { useEffect, useRef, useState } from "react";
import { api, type TechniqueAnalysis, type TechniqueLift } from "../../lib/api";
import { FRAME_STEP_S, loadPose, once, poseRow, type PoseRow } from "../../lib/pose";

const MAX_SECONDS = 120;
const LIFTS: { id: TechniqueLift; label: string }[] = [
  { id: "squat", label: "Przysiad: głębokość" },
  { id: "bench", label: "Ława: pauza" },
];
// Kości szkieletu w kolejności stawów z `lib/pose.ts` (0 lewy bark … 11 prawa kostka).
const BONES = [
  [0, 1], [0, 2], [2, 4], [1, 3], [3, 5], [0, 6], [1, 7], [6, 7], [6, 8], [8, 10], [7, 9], [9, 11],
];
const VERDICT_CLASS = { deep: "vid-good", borderline: "vid-warn", high: "vid-bad" } as const;

type Stage =
  | { kind: "idle" }
  | { kind: "loading" }
  | { kind: "reading"; done: number; total: number }
  | { kind: "sending" }
  | { kind: "result"; result: TechniqueAnalysis }
  | { kind: "error"; message: string };

/**
 * Trening → Wideo (próba, 07.12.2026). Telefon przewija nagranie co 0,05 s, MediaPipe
 * znajduje stawy, a serwer liczy powtórzenia, pauzę i głębokość. Wideo nie opuszcza telefonu.
 */
export function VideoCheck() {
  const [lift, setLift] = useState<TechniqueLift>("squat");
  const [stage, setStage] = useState<Stage>({ kind: "idle" });
  const [src, setSrc] = useState<string | null>(null);
  const video = useRef<HTMLVideoElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const cancelled = useRef(false);

  // Wyjście z widoku przerywa analizę; poprzednie nagranie zwalnia pamięć.
  useEffect(() => () => void (cancelled.current = true), []);
  useEffect(() => () => void (src && URL.revokeObjectURL(src)), [src]);

  const busy = stage.kind === "loading" || stage.kind === "reading" || stage.kind === "sending";

  async function analyze(file: File) {
    const url = URL.createObjectURL(file);
    setSrc(url);
    cancelled.current = false;
    setStage({ kind: "loading" });
    try {
      const pose = await loadPose();
      const el = video.current;
      if (!el) return;
      if (el.src !== url) el.src = url; // React mógł jeszcze nie odświeżyć elementu
      if (el.readyState < 1) await once(el, "loadedmetadata");
      if (!Number.isFinite(el.duration) || el.duration <= 0) throw new Error("Nie mogę odczytać długości nagrania.");
      if (el.duration > MAX_SECONDS) throw new Error("Nagranie ma ponad 2 minuty. Przytnij je w Zdjęciach do jednej serii.");
      // iOS dekoduje klatki dopiero po pierwszym odtworzeniu.
      await el.play().catch(() => undefined);
      el.pause();

      const total = Math.floor(el.duration / FRAME_STEP_S) + 1;
      const rows: PoseRow[] = [];
      let stamp = 0;
      for (let i = 0; i < total; i++) {
        if (cancelled.current) return setStage({ kind: "idle" });
        const t = Math.min(i * FRAME_STEP_S, el.duration);
        el.currentTime = t;
        await once(el, "seeked");
        stamp = Math.max(stamp + 1, Math.round(performance.now()));
        const found = pose.detectForVideo(el, stamp).landmarks[0];
        const row = poseRow(t, found);
        rows.push(row);
        draw(canvas.current, el, row);
        if (i % 5 === 0) setStage({ kind: "reading", done: i + 1, total });
      }
      setStage({ kind: "sending" });
      const result = await api.post<TechniqueAnalysis>("/api/technique/analyze", {
        lift,
        aspect: el.videoWidth / el.videoHeight,
        frames: rows,
      });
      setStage({ kind: "result", result });
    } catch (error) {
      setStage({
        kind: "error",
        message: error instanceof Error ? error.message : "Analiza się nie udała.",
      });
    }
  }

  return (
    <section className="card vid">
      <h2>Technika z wideo (próba)</h2>
      <p className="muted">
        Telefon na statywie na wysokości bioder, z boku albo pod kątem 45°. Cała sylwetka w kadrze, nikt
        inny w tle. Jedna seria na nagranie, najwyżej 2 minuty.
      </p>

      <fieldset className="segmented vid-lift" disabled={busy}>
        <legend className="visually-hidden">Co sprawdzić</legend>
        {LIFTS.map((l) => (
          <label key={l.id} className={lift === l.id ? "active" : ""}>
            <input type="radio" name="video-lift" checked={lift === l.id} onChange={() => setLift(l.id)} />
            {l.label}
          </label>
        ))}
      </fieldset>

      <label className={`file vid-pick${busy ? " busy" : ""}`}>
        Wybierz albo nagraj wideo
        <input
          type="file"
          accept="video/*"
          disabled={busy}
          onChange={(e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (file) void analyze(file);
          }}
        />
      </label>

      <div className="vid-frame" hidden={!src}>
        <video ref={video} src={src ?? undefined} muted playsInline preload="auto" />
        <canvas ref={canvas} />
      </div>

      {stage.kind === "loading" && <p className="muted">Wczytuję model rozpoznawania sylwetki…</p>}
      {stage.kind === "reading" && (
        <div className="vid-progress">
          <progress max={stage.total} value={stage.done} />
          <span className="muted">
            Klatka {stage.done} z {stage.total}
          </span>
          <button type="button" className="link" onClick={() => (cancelled.current = true)}>
            Przerwij
          </button>
        </div>
      )}
      {stage.kind === "sending" && <p className="muted">Liczę powtórzenia…</p>}
      {stage.kind === "error" && <p className="error">{stage.message}</p>}
      {stage.kind === "result" && <VideoResult result={stage.result} />}

      <p className="muted vid-note">
        Model pobiera się z sieci przy pierwszej analizie. Na serwer trafiają tylko punkty stawów, wynik nie
        jest zapisywany.
      </p>
    </section>
  );
}

function VideoResult({ result }: { result: TechniqueAnalysis }) {
  const used = result.frames_total ? Math.round((100 * result.frames_used) / result.frames_total) : 0;
  return (
    <div className="vid-result">
      <p className="vid-summary">{result.summary}</p>
      {result.reps.length > 0 && (
        <ul className="vid-reps">
          {result.reps.map((r) => (
            <li key={r.n} className={r.verdict ? VERDICT_CLASS[r.verdict] : undefined}>
              {r.text}
            </li>
          ))}
        </ul>
      )}
      {result.warnings.map((w) => (
        <p key={w} className="error">
          {w}
        </p>
      ))}
      <MotionChart result={result} />
      <p className="muted">
        Sylwetka widoczna na {used}% klatek
        {result.side ? `, mierzę stronę ${result.side === "left" ? "lewą" : "prawą"}` : ""}.
      </p>
    </div>
  );
}

/** Wysokość bioder (przysiad) albo sztangi (ława) w czasie; pauzy zaznaczone tłem. */
function MotionChart({ result }: { result: TechniqueAnalysis }) {
  const points = result.chart;
  if (points.length < 2) return null;
  const end = points[points.length - 1][0] || 1;
  const W = 300;
  const H = 90;
  const x = (s: number) => (s / end) * W;
  const y = (h: number) => 4 + (1 - h) * (H - 8);
  const line = points.map(([s, h], i) => `${i ? "L" : "M"}${x(s).toFixed(1)},${y(h).toFixed(1)}`).join(" ");
  return (
    <svg className="vid-chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Ruch w czasie, pauzy zaznaczone">
      {result.pauses.map(([a, b]) => (
        <rect key={a} x={x(a)} y={0} width={Math.max(2, x(b) - x(a))} height={H} className="vid-pause" />
      ))}
      <path d={line} className="vid-line" />
    </svg>
  );
}

function draw(target: HTMLCanvasElement | null, el: HTMLVideoElement, row: PoseRow) {
  const ctx = target?.getContext("2d");
  if (!target || !ctx) return;
  if (target.width !== el.videoWidth) target.width = el.videoWidth;
  if (target.height !== el.videoHeight) target.height = el.videoHeight;
  ctx.clearRect(0, 0, target.width, target.height);
  const at = (i: number) => {
    const p = row.p[i];
    return p && p[2] >= 0.5 ? ([p[0] * target.width, p[1] * target.height] as const) : null;
  };
  ctx.lineWidth = Math.max(2, target.width / 200);
  ctx.strokeStyle = "#f5f1e8";
  for (const [a, b] of BONES) {
    const pa = at(a);
    const pb = at(b);
    if (!pa || !pb) continue;
    ctx.beginPath();
    ctx.moveTo(...pa);
    ctx.lineTo(...pb);
    ctx.stroke();
  }
  ctx.fillStyle = "#e8b04a";
  for (let i = 0; i < row.p.length; i++) {
    const p = at(i);
    if (!p) continue;
    ctx.beginPath();
    ctx.arc(p[0], p[1], ctx.lineWidth * 1.5, 0, Math.PI * 2);
    ctx.fill();
  }
}
