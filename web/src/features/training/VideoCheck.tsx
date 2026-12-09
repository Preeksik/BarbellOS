import { useMutation } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { api, type TechniqueAnalysis, type TechniqueLift, type TechniqueRep } from "../../lib/api";
import { mutationKeys, type TechniquePutInput } from "../../lib/offline";
import { FRAME_STEP_S, loadPose, nearestRow, once, poseRow, timeLeft, type PoseRow } from "../../lib/pose";
import { capturePath, captureStill, drawPreview, type PathPoint, wristPoint } from "./videoDraw";

const MAX_SECONDS = 120;
// Miniatury do zapisu: mniejsze i mocniej ściśnięte niż zdjęcia na ekranie (kilka kB każda).
const THUMB_PX = 160;
const THUMB_QUALITY = 0.7;
export const LIFTS: { id: TechniqueLift; label: string; place: string }[] = [
  { id: "squat", label: "Przysiad: głębokość", place: "z boku, na wysokości bioder, ok. 3 m od siebie" },
  { id: "bench", label: "Ława: pauza", place: "z boku, na wysokości ławki" },
  { id: "deadlift", label: "Martwy: start i blokada", place: "z boku, na wysokości bioder, ok. 3 m od siebie" },
];
const VERDICT = {
  deep: { label: "Głęboko", light: "vid-light-white" },
  borderline: { label: "Na granicy", light: "vid-light-yellow" },
  high: { label: "Za płytko", light: "vid-light-red" },
  locked: { label: "Zablokowane", light: "vid-light-white" },
  soft: { label: "Niedoprostowane", light: "vid-light-red" },
} as const;

/** Ćwiczenie w sesji, przy którym zapisujemy wynik (otwarte z karty ćwiczenia). */
export type VideoTarget = { session_key: string; ex_index: number; lift: TechniqueLift; label: string };

type Step = "model" | "scan" | "count";
const STEPS: { id: Step; label: string }[] = [
  { id: "model", label: "Model rozpoznawania sylwetki" },
  { id: "scan", label: "Szukam sylwetki na klatkach" },
  { id: "count", label: "Liczę powtórzenia" },
];

type Stage =
  | { kind: "idle" }
  | { kind: "working"; step: Step; done: number; total: number; left: string | null }
  | {
      kind: "result";
      result: TechniqueAnalysis;
      stills: Record<number, string>;
      thumbs: Record<number, string>;
      path: string | null;
      analyzedAt: string;
    }
  | { kind: "error"; message: string };

class Cancelled extends Error {}

/**
 * Trening → Wideo (próba, 07.12.2026). Telefon przewija nagranie co 0,05 s, MediaPipe
 * znajduje stawy, a serwer liczy powtórzenia, pauzę, głębokość, blokadę i ścieżkę sztangi.
 * Wideo nie opuszcza telefonu. Otwarte z karty ćwiczenia (`target`) zapisuje przy nim
 * same liczby i małe miniatury (09.12.2026).
 */
export function VideoCheck({ target }: { target?: VideoTarget }) {
  const [picked, setLift] = useState<TechniqueLift>("squat");
  const lift = target?.lift ?? picked;
  const save = useMutation<void, Error, TechniquePutInput>({ mutationKey: mutationKeys.techniquePut });
  const [stage, setStage] = useState<Stage>({ kind: "idle" });
  const [src, setSrc] = useState<string | null>(null);
  const video = useRef<HTMLVideoElement>(null);
  const preview = useRef<HTMLCanvasElement>(null);
  const cancelled = useRef(false);

  // Wyjście z widoku przerywa analizę; poprzednie nagranie zwalnia pamięć.
  useEffect(() => () => void (cancelled.current = true), []);
  useEffect(() => () => void (src && URL.revokeObjectURL(src)), [src]);

  const working = stage.kind === "working";

  async function analyze(file: File) {
    const url = URL.createObjectURL(file);
    setSrc(url);
    save.reset();
    cancelled.current = false;
    const show = (step: Step, done = 0, total = 0, left: string | null = null) =>
      setStage({ kind: "working", step, done, total, left });
    show("model");
    let lock: WakeLockSentinel | undefined;
    try {
      lock = await navigator.wakeLock?.request("screen").catch(() => undefined);
      const el = video.current;
      if (!el) return;
      if (el.src !== url) el.src = url; // React mógł jeszcze nie odświeżyć elementu
      if (el.readyState < 1) await once(el, "loadedmetadata");
      if (!Number.isFinite(el.duration) || el.duration <= 0) throw new Error("Nie mogę odczytać długości nagrania.");
      if (el.duration > MAX_SECONDS) {
        throw new Error("Nagranie ma ponad 2 minuty. Przytnij je w Zdjęciach do jednej serii.");
      }
      // iOS dekoduje klatki dopiero po pierwszym odtworzeniu.
      await el.play().catch(() => undefined);
      el.pause();
      await seek(el, 0);
      drawPreview(preview.current, el);

      const pose = await loadPose();
      const total = Math.floor(el.duration / FRAME_STEP_S) + 1;
      const rows: PoseRow[] = [];
      const trail: PathPoint[] = [];
      const started = performance.now();
      let stamp = 0;
      show("scan", 0, total);
      for (let i = 0; i < total; i++) {
        if (cancelled.current) throw new Cancelled();
        const t = Math.min(i * FRAME_STEP_S, el.duration);
        await seek(el, t);
        stamp = Math.max(stamp + 1, Math.round(performance.now()));
        const row = poseRow(t, pose.detectForVideo(el, stamp).landmarks[0]);
        rows.push(row);
        const wrist = wristPoint(row);
        if (wrist) trail.push(wrist);
        drawPreview(preview.current, el, row, trail);
        if (i % 3 === 0) show("scan", i + 1, total, timeLeft(i + 1, total, performance.now() - started));
      }

      show("count", total, total);
      const result = await api.post<TechniqueAnalysis>("/api/technique/analyze", {
        lift,
        aspect: el.videoWidth / el.videoHeight,
        frames: rows,
      });
      // Zdjęcia z dołu każdego powtórzenia (martwy: z oderwania), z tych samych punktów,
      // które dostał serwer. Do zapisu przy ćwiczeniu dodatkowo mniejsze miniatury.
      const stills: Record<number, string> = {};
      const thumbs: Record<number, string> = {};
      for (const rep of result.reps) {
        const row = nearestRow(rows, rep.bottom_s);
        if (!row || cancelled.current) continue;
        await seek(el, row.t);
        const image = captureStill(el, row, result.lift, result.side);
        if (image) stills[rep.n] = image;
        if (target) {
          const thumb = captureStill(el, row, result.lift, result.side, THUMB_PX, THUMB_QUALITY);
          if (thumb) thumbs[rep.n] = thumb;
        }
      }
      // Ścieżka sztangi na klatce z dołu pierwszego powtórzenia (albo z połowy nagrania).
      let path: string | null = null;
      if (result.bar_path && result.bar_path.length > 1 && !cancelled.current) {
        await seek(el, result.reps[0]?.bottom_s ?? el.duration / 2);
        path = capturePath(el, result.bar_path);
      }
      setStage({ kind: "result", result, stills, thumbs, path, analyzedAt: new Date().toISOString() });
    } catch (error) {
      if (error instanceof Cancelled) return setStage({ kind: "idle" });
      const message = document.hidden
        ? "Analiza przerwana: aplikacja zeszła do tła. Wybierz nagranie jeszcze raz i nie blokuj telefonu."
        : error instanceof Error
          ? error.message
          : "Analiza się nie udała.";
      setStage({ kind: "error", message });
    } finally {
      void lock?.release().catch(() => undefined);
    }
  }

  const picker = (label: string, primary: boolean) => (
    <label className={`file button vid-pick${primary ? " primary" : ""}`}>
      {label}
      <input
        type="file"
        accept="video/*"
        onChange={(e) => {
          const file = e.target.files?.[0];
          e.target.value = "";
          if (file) void analyze(file);
        }}
      />
    </label>
  );
  const place = LIFTS.find((l) => l.id === lift)?.place;

  const saveResult = () => {
    if (stage.kind !== "result" || !target) return;
    const { result, thumbs, analyzedAt } = stage;
    save.mutate({
      id: crypto.randomUUID(),
      session_key: target.session_key,
      ex_index: target.ex_index,
      lift: result.lift,
      analyzed_at: analyzedAt,
      summary: result.summary,
      reps: result.reps,
      thumbs,
      frames_total: result.frames_total,
      frames_used: result.frames_used,
    });
  };

  return (
    <section className={target ? "vid vid-inline" : "card vid"}>
      {target ? <h3>Wideo: {target.label}</h3> : <h2>Technika z wideo</h2>}

      {/* Wideo zostaje w układzie pod podglądem: iOS dekoduje klatki tylko z widocznego elementu. */}
      <div className="vid-stage" hidden={!working}>
        <video ref={video} src={src ?? undefined} muted playsInline preload="auto" />
        <canvas ref={preview} />
        {working && <StageBadge stage={stage} />}
      </div>

      {working && (
        <Progress
          stage={stage}
          onCancel={() => {
            cancelled.current = true;
          }}
        />
      )}

      {!working && (
        <>
          {!target && (
            <fieldset className="segmented vid-lift">
              <legend className="visually-hidden">Co sprawdzić</legend>
              {LIFTS.map((l) => (
                <label key={l.id} className={lift === l.id ? "active" : ""}>
                  <input type="radio" name="video-lift" checked={lift === l.id} onChange={() => setLift(l.id)} />
                  {l.label}
                </label>
              ))}
            </fieldset>
          )}

          {stage.kind === "error" && <p className="error">{stage.message}</p>}
          {stage.kind === "result" && <VideoResult result={stage.result} stills={stage.stills} path={stage.path} />}
          {stage.kind === "result" && target && stage.result.reps.length > 0 && (
            <div className="vid-save">
              {save.isIdle ? (
                <button type="button" className="primary" onClick={saveResult}>
                  Zapisz przy ćwiczeniu
                </button>
              ) : (
                <p className={save.isError ? "error" : "muted"} role="status">
                  {save.isError
                    ? `Nie zapisano: ${save.error.message}`
                    : save.isPaused
                      ? "Zapisane w telefonie; wyśle się po powrocie sieci."
                      : save.isPending
                        ? "Zapisuję…"
                        : "Zapisano przy ćwiczeniu. Porównanie z poprzednią analizą jest w Trening → Wideo."}
                </p>
              )}
            </div>
          )}

          {stage.kind === "result" ? (
            <details className="vid-tips">
              <summary>Jak ustawić telefon</summary>
              <Tips place={place} />
            </details>
          ) : (
            <Tips place={place} />
          )}
          {picker(stage.kind === "result" ? "Sprawdź kolejne nagranie" : "Wybierz nagranie", !target || stage.kind !== "result")}
          <p className="muted vid-note">
            {target
              ? "Nagranie zostaje na telefonie. Na serwer trafiają punkty stawów, a po zapisie same liczby i małe zdjęcia z dołu powtórzeń."
              : "Nagranie zostaje na telefonie. Na serwer trafiają tylko punkty stawów. Wynik zapiszesz, gdy otworzysz wideo z karty ćwiczenia w sesji."}
          </p>
        </>
      )}
    </section>
  );
}

function seek(el: HTMLVideoElement, t: number) {
  const done = once(el, "seeked");
  el.currentTime = t;
  return done;
}

function Tips({ place }: { place?: string }) {
  return (
    <ul className="vid-tiplist">
      <li>Telefon na statywie {place}.</li>
      <li>Cała sylwetka w kadrze, nikt inny w tle. Obcisłe spodenki pomagają znaleźć biodro.</li>
      <li>Jedna seria na nagranie, najwyżej 2 minuty.</li>
    </ul>
  );
}

function StageBadge({ stage }: { stage: Stage }) {
  if (stage.kind !== "working") return null;
  const pct = stage.total ? Math.floor((100 * stage.done) / stage.total) : 0;
  return (
    <p className="vid-badge" aria-hidden="true">
      {stage.step === "model" ? "Przygotowuję" : stage.step === "scan" ? `${pct}%` : "Liczę"}
    </p>
  );
}

function Progress({ stage, onCancel }: { stage: Stage; onCancel: () => void }) {
  if (stage.kind !== "working") return null;
  const current = STEPS.findIndex((s) => s.id === stage.step);
  const pct = stage.total ? (100 * stage.done) / stage.total : 0;
  const note = (step: Step) => {
    if (step === "model") return current > 0 ? "gotowy" : "pobieram; za pierwszym razem do minuty";
    if (step === "scan" && stage.step === "scan") {
      return [`klatka ${stage.done} z ${stage.total}`, stage.left].filter(Boolean).join(", ");
    }
    return null;
  };
  return (
    <div className="vid-progress">
      <div
        className="vid-bar"
        role="progressbar"
        aria-label="Postęp analizy"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(pct)}
      >
        <span style={{ width: `${stage.step === "count" ? 100 : pct}%` }} />
      </div>
      <ol className="vid-steps">
        {STEPS.map((s, i) => (
          <li key={s.id} className={i < current ? "vid-step-done" : i === current ? "vid-step-now" : undefined}>
            <span className="vid-step-mark" aria-hidden="true" />
            <span>
              {s.label}
              {i <= current && note(s.id) && <small>{note(s.id)}</small>}
            </span>
          </li>
        ))}
      </ol>
      <p className="muted vid-hold">Nie blokuj telefonu i nie przełączaj aplikacji do końca analizy.</p>
      <button type="button" onClick={onCancel}>
        Przerwij
      </button>
    </div>
  );
}

function VideoResult({
  result,
  stills,
  path,
}: {
  result: TechniqueAnalysis;
  stills: Record<number, string>;
  path: string | null;
}) {
  const used = result.frames_total ? Math.round((100 * result.frames_used) / result.frames_total) : 0;
  return (
    <div className="vid-result">
      {result.lift !== "bench" && result.reps.length > 0 && (
        <div className="vid-lights" aria-hidden="true">
          {result.reps.map((r) => (
            <span key={r.n} className={`vid-light ${r.verdict ? VERDICT[r.verdict].light : ""}`} />
          ))}
        </div>
      )}
      <p className="vid-summary">{result.summary}</p>
      {result.warnings.map((w) => (
        <p key={w} className="error">
          {w}
        </p>
      ))}
      {result.reps.length > 0 && (
        <ol className="vid-reps">
          {result.reps.map((r) => (
            <RepRow key={r.n} rep={r} still={stills[r.n]} lift={result.lift} />
          ))}
        </ol>
      )}
      {path && (
        <figure className="vid-path">
          <img src={path} alt="Ścieżka sztangi z całej serii na klatce nagrania" />
          <figcaption>
            Ścieżka sztangi (środek dłoni) z całej serii. Przerywana linia to pion od startu: im dalej od niej
            linia, tym bardziej sztanga ucieka w przód albo w tył.
          </figcaption>
        </figure>
      )}
      <MotionChart result={result} />
      <p className="muted vid-meta">
        Sylwetka widoczna na {used}% klatek
        {result.side ? `, mierzę stronę ${result.side === "left" ? "lewą" : "prawą"}` : ""}.
      </p>
    </div>
  );
}

export function stillAlt(lift: TechniqueLift, n: number): string {
  if (lift === "deadlift") return `Oderwanie sztangi, powtórzenie ${n}`;
  return `Dół powtórzenia ${n}${lift === "squat" ? ", przerywana linia na wysokości kolana" : ""}`;
}

function RepRow({ rep, still, lift }: { rep: TechniqueRep; still?: string; lift: TechniqueLift }) {
  const verdict = rep.verdict ? VERDICT[rep.verdict] : null;
  return (
    <li className="vid-rep">
      {still ? (
        <img src={still} alt={stillAlt(lift, rep.n)} />
      ) : (
        <span className="vid-rep-blank" aria-hidden="true" />
      )}
      <div>
        <p className="vid-rep-head">
          <span className="vid-rep-n">{rep.n}</span>
          {verdict && <span className={`vid-light vid-light-sm ${verdict.light}`} aria-hidden="true" />}
          {verdict ? verdict.label : rep.detail}
        </p>
        {verdict && <p className="vid-rep-detail">{rep.detail}</p>}
      </div>
    </li>
  );
}

/** Wysokość bioder (przysiad) albo sztangi (ława, martwy) w czasie; pauzy zaznaczone tłem. */
function MotionChart({ result }: { result: TechniqueAnalysis }) {
  const points = result.chart;
  if (points.length < 2) return null;
  const end = points[points.length - 1][0] || 1;
  const W = 300;
  const H = 80;
  const x = (s: number) => (s / end) * W;
  const y = (h: number) => 4 + (1 - h) * (H - 8);
  const line = points.map(([s, h], i) => `${i ? "L" : "M"}${x(s).toFixed(1)},${y(h).toFixed(1)}`).join(" ");
  const what = result.lift === "squat" ? "bioder" : "sztangi";
  const paused = result.lift !== "deadlift";
  return (
    <figure className="vid-chart">
      <svg
        viewBox={`0 0 ${W} ${H}`}
        role="img"
        aria-label={`Wysokość ${what} w czasie${paused ? ", pauzy zaznaczone" : ""}`}
      >
        {result.pauses.map(([a, b]) => (
          <rect key={a} x={x(a)} y={0} width={Math.max(2, x(b) - x(a))} height={H} className="vid-pause" />
        ))}
        <path d={line} className="vid-line" />
      </svg>
      <figcaption>
        <span>0 s</span>
        <span>{paused ? `Wysokość ${what}, żółte pasy to pauzy na dole` : `Wysokość ${what}`}</span>
        <span>{Math.round(end)} s</span>
      </figcaption>
    </figure>
  );
}
