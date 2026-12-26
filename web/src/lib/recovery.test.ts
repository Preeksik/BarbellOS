import { describe, expect, it } from "vitest";
import type { HealthRecovery } from "./api";
import { STATE_LABELS, recoveryBadge, signalTiles, sleepText, valueText } from "./recovery";

describe("regeneracja na ekranie", () => {
  it("zapisuje sen w godzinach i minutach", () => {
    expect(sleepText(425)).toBe("7 h 05 min");
    expect(sleepText(59.6)).toBe("1 h 00 min");
    expect(sleepText(null)).toBe("–");
  });

  it("zaokrągla HRV i tętno, brak zostaje brakiem", () => {
    expect(valueText(61.4, " ms")).toBe("61 ms");
    expect(valueText(null, "/min")).toBe("–");
    expect(valueText(0, "/min")).toBe("0/min");
  });

  it("ma nazwę dla każdego stanu", () => {
    expect(Object.keys(STATE_LABELS).sort()).toEqual(
      ["collecting", "green", "no_data", "red", "yellow"].sort(),
    );
  });

  const signal = (key: string, today: string | null, usual: string | null, flagged = false) =>
    ({ key, name: key, today, usual, flagged }) as HealthRecovery["signals"][number];

  it("plakietka liczy tylko pomiary porównane ze średnią", () => {
    const data = (state: string, signals: HealthRecovery["signals"]) =>
      ({ state, signals, collected: 5, needed: 14 }) as HealthRecovery;
    const sleep = signal("sleep", "7 h 05 min", "7 h 20 min");
    expect(recoveryBadge(data("green", [sleep, signal("hrv", "60 ms", null)]))).toBe("1/1 w normie");
    expect(recoveryBadge(data("yellow", [sleep, signal("hrv", "40 ms", "60 ms", true)]))).toBe("1/2 w normie");
    expect(recoveryBadge(data("collecting", [sleep]))).toBe("5 / 14 nocy");
    expect(recoveryBadge(data("no_data", [signal("sleep", null, "7 h 20 min")]))).toBeNull();
  });

  it("kafelki są zawsze trzy, brakujący pomiar nie udaje zera", () => {
    const tiles = signalTiles([signal("hrv", "40 ms", "60 ms", true)]);
    expect(tiles.map((t) => t.label)).toEqual(["Sen", "HRV", "Tętno"]);
    expect(tiles[0]).toMatchObject({ today: null, usual: null, flagged: false });
    expect(tiles[1]).toMatchObject({ today: "40 ms", flagged: true });
  });
});
