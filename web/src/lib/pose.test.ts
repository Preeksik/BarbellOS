import { describe, expect, it } from "vitest";
import pkg from "../../package.json";
import { cropBox, JOINT_INDEX, MEDIAPIPE_VERSION, nearestRow, poseRow, timeLeft } from "./pose";

describe("punkty ciała do wysłania", () => {
  it("silnik z sieci ma tę samą wersję co biblioteka", () => {
    expect(pkg.dependencies["@mediapipe/tasks-vision"]).toBe(MEDIAPIPE_VERSION);
  });

  it("12 stawów w kolejności z serwera, zaokrąglone", () => {
    const pose = Array.from({ length: 33 }, (_, i) => ({ x: i / 100, y: 0.123456, z: 0, visibility: 0.98765 }));
    const row = poseRow(1.23456, pose);
    expect(row.t).toBe(1.235);
    expect(row.p).toHaveLength(12);
    expect(row.p[0]).toEqual([0.11, 0.1235, 0.9877]); // lewy bark
    expect(row.p[6]?.[0]).toBe(0.23); // lewe biodro
    expect(JOINT_INDEX.at(-1)).toBe(28);
  });

  it("klatka bez sylwetki to same braki", () => {
    expect(poseRow(0, undefined).p.every((p) => p === null)).toBe(true);
  });
});

describe("pomocnicze do ekranu analizy", () => {
  it("czas do końca z tempa, dopiero po kilku klatkach", () => {
    expect(timeLeft(5, 100, 1000)).toBeNull();
    expect(timeLeft(50, 100, 10_000)).toBe("zostało ok. 10 s");
    expect(timeLeft(100, 1200, 10_000)).toBe("zostało ok. 2 min");
    expect(timeLeft(100, 100, 10_000)).toBeNull();
  });

  it("najbliższa klatka", () => {
    const rows = [0, 0.05, 0.1, 0.15].map((t) => poseRow(t, undefined));
    expect(nearestRow(rows, 0.11)?.t).toBe(0.1);
    expect(nearestRow([], 1)).toBeUndefined();
  });

  it("wycinek wokół stawów mieści się w kadrze", () => {
    const box = cropBox(
      [
        [500, 900],
        [600, 1100],
      ],
      1080,
      1920,
    );
    expect(box.size).toBeCloseTo(378); // 35% szerokości, bo stawy są blisko siebie
    expect(box.x + box.size / 2).toBeCloseTo(550);
    const edge = cropBox([[1070, 1900]], 1080, 1920);
    expect(edge.x + edge.size).toBeLessThanOrEqual(1080);
    expect(edge.y + edge.size).toBeLessThanOrEqual(1920);
    expect(cropBox([], 1920, 1080)).toEqual({ x: 420, y: 0, size: 1080 });
  });
});
