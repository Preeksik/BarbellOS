/**
 * Technika z wideo (próba, 07.12.2026): punkty ciała z MediaPipe Pose na telefonie.
 *
 * Wideo nie wychodzi z telefonu. Na serwer idą tylko współrzędne 12 stawów z kolejnych
 * klatek, a powtórzenia, pauzę i głębokość liczy `backend/app/core/technique.py`.
 * Biblioteka (ok. 150 kB) wczytuje się dopiero przy pierwszej analizie, a silnik WebAssembly
 * i model pobierają się z sieci: są większe niż limit pamięci offline aplikacji.
 */
import type { NormalizedLandmark, PoseLandmarker } from "@mediapipe/tasks-vision";

/** Ta sama wersja co w package.json: silnik WebAssembly musi pasować do biblioteki. */
export const MEDIAPIPE_VERSION = "1.3.0";
const WASM_URL = `https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${MEDIAPIPE_VERSION}/wasm`;
const MODEL_URL =
  "https://huggingface.co/litert-community/MediaPipe-PoseLandmarker-Full/resolve/main/pose_landmarker_full.task";

/** Indeksy MediaPipe w kolejności `JOINTS` z `core/technique.py`: barki, łokcie, nadgarstki, biodra, kolana, kostki. */
export const JOINT_INDEX = [11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28];
/** Odstęp między analizowanymi klatkami: 20 na sekundę, pauza z dokładnością do 0,05 s. */
export const FRAME_STEP_S = 0.05;

export type PoseRow = { t: number; p: ([number, number, number] | null)[] };

/** Klatka do wysłania: 12 stawów jako [x, y, pewność]; bez sylwetki same braki. */
export function poseRow(t: number, pose: NormalizedLandmark[] | undefined): PoseRow {
  return {
    t: Math.round(t * 1000) / 1000,
    p: JOINT_INDEX.map((i) => {
      const point = pose?.[i];
      return point ? [round(point.x), round(point.y), round(point.visibility ?? 0)] : null;
    }),
  };
}

const round = (value: number) => Math.round(value * 10000) / 10000;

let landmarker: Promise<PoseLandmarker> | null = null;

/** Model wczytany raz na sesję; najpierw karta graficzna, przy błędzie procesor. */
export function loadPose(): Promise<PoseLandmarker> {
  landmarker ??= (async () => {
    const { FilesetResolver, PoseLandmarker } = await import("@mediapipe/tasks-vision");
    const vision = await FilesetResolver.forVisionTasks(WASM_URL);
    const create = (delegate: "GPU" | "CPU") =>
      PoseLandmarker.createFromOptions(vision, {
        baseOptions: { modelAssetPath: MODEL_URL, delegate },
        runningMode: "VIDEO",
        numPoses: 1,
      });
    try {
      return await create("GPU");
    } catch {
      return await create("CPU");
    }
  })().catch((error) => {
    landmarker = null; // następna próba pobierze model od nowa
    throw error;
  });
  return landmarker;
}

/** Czeka na zdarzenie elementu wideo; po czasie kończy się błędem zamiast wisieć. */
export function once(target: HTMLVideoElement, event: string, timeoutMs = 10_000): Promise<void> {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      target.removeEventListener(event, done);
      reject(new Error("Wideo nie odpowiada. Spróbuj krótszego nagrania."));
    }, timeoutMs);
    function done() {
      clearTimeout(timer);
      resolve();
    }
    target.addEventListener(event, done, { once: true });
  });
}
