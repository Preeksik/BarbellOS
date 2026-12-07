import { describe, expect, it } from "vitest";
import pkg from "../../package.json";
import { JOINT_INDEX, MEDIAPIPE_VERSION, poseRow } from "./pose";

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
