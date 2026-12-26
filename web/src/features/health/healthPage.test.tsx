import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { HealthRecovery, HealthSteps, HealthTypeSummary, HeartDay, VitalsDay, Weight } from "../../lib/api";
import type { TileKey } from "../../lib/bento";
import { shiftDay, toIsoDay } from "../../lib/diary";
import { WEIGHT_KEY } from "../../lib/offline";
import { BandBento } from "./BandBento";
import { HealthPage } from "./HealthPage";
import { SyncStrip } from "./SyncStrip";

const TODAY = toIsoDay(new Date());
const YESTERDAY = shiftDay(TODAY, -1);

const day = (date: string, over: Partial<VitalsDay> = {}): VitalsDay => ({
  date,
  heart_avg: null,
  heart_high: null,
  spo2_avg: null,
  spo2_low: null,
  energy_kcal: null,
  ...over,
});

const VITALS = [
  day(YESTERDAY, { heart_avg: 71, heart_high: 141, spo2_avg: 96, spo2_low: 92, energy_kcal: 612 }),
  day(TODAY),
];

const STEPS: HealthSteps = {
  days: [
    { date: YESTERDAY, steps: 10250 },
    { date: TODAY, steps: 5120 },
  ],
  average: 11300,
  average_days: 20,
  min_days: 7,
};

const HEART: HeartDay = {
  date: YESTERDAY,
  average: 71,
  low: { minute: 250, bpm: 48 },
  high: { minute: 1050, bpm: 141 },
  points: [
    { minute: 240, bpm: 50 },
    { minute: 250, bpm: 48 },
    { minute: 1050, bpm: 141 },
  ],
  hours: [
    { minute: 240, bpm: 49 },
    { minute: 1020, bpm: 141 },
  ],
};

const RECOVERY: HealthRecovery = {
  state: "yellow",
  headline: "Jeden pomiar odbiega od Twojej normy.",
  signals: [
    { key: "sleep", name: "Sen", today: "7 h 05 min", usual: "7 h 20 min", flagged: false },
    { key: "hrv", name: "HRV", today: "41 ms", usual: "60 ms", flagged: true },
    { key: "resting_hr", name: "Tętno spoczynkowe", today: "52/min", usual: null, flagged: false },
  ],
  collected: 20,
  needed: 14,
  nights: [{ date: TODAY, sleep_min: 425, hrv_ms: 41, resting_hr: 52 }],
};

const SUMMARY: HealthTypeSummary[] = [
  {
    type: "steps",
    count: 24,
    last_starts_at: `${TODAY}T00:00:00Z`,
    last_value: 5120,
    last_label: null,
    unit: "count",
    source: "health_day",
    last_received_at: new Date().toISOString(),
  },
];

const WEIGHT = {
  entries: [{ date: TODAY, kg: 78.4, source: "manual", trend: 78.6 }],
  trend_kg: 78.6,
  rate_week: -0.35,
  start: null,
} as unknown as Weight;

type Data = {
  vitals?: VitalsDay[];
  steps?: HealthSteps;
  recovery?: HealthRecovery;
  summary?: HealthTypeSummary[];
};

const FULL: Data = { vitals: VITALS, steps: STEPS, recovery: RECOVERY, summary: SUMMARY };
const EMPTY: Data = {
  vitals: [day(YESTERDAY), day(TODAY)],
  steps: { days: [{ date: TODAY, steps: null }], average: null, average_days: 0, min_days: 7 },
  recovery: { ...RECOVERY, state: "collecting", signals: [], collected: 0, nights: [] },
  summary: [],
};

function render(node: ReactNode, data: Data): string {
  const client = new QueryClient();
  if (data.vitals) client.setQueryData(["health-vitals", TODAY], { days: data.vitals });
  if (data.steps) client.setQueryData(["health-steps", TODAY], data.steps);
  if (data.recovery) client.setQueryData(["health-recovery", TODAY], data.recovery);
  if (data.summary) client.setQueryData(["health-summary"], data.summary);
  client.setQueryData(["health-heart", YESTERDAY], HEART);
  client.setQueryData(WEIGHT_KEY, WEIGHT);
  const html = renderToStaticMarkup(<QueryClientProvider client={client}>{node}</QueryClientProvider>);
  return html.replace(/\u00a0/g, " ");
}

const text = (html: string) => html.replace(/<[^>]*>/g, "");
const panels = (html: string) => [...html.matchAll(/hlth-panel[^>]*><h2>([^<]*)/g)].map((m) => m[1]);
const pressed = (html: string) =>
  [...html.matchAll(/aria-pressed="true".*?<b>([^<]*)<\/b>/g)].map((m) => m[1]);

describe("Zdrowie: dwa widoki", () => {
  it("widok opaski: bez karty wagi", () => {
    const html = render(<HealthPage section="band" onSection={() => {}} />, FULL);
    expect(html).toMatch(/class="active"><input[^>]*checked=""[^>]*\/>Opaska i regeneracja/);
    expect(html).toContain("Regeneracja</h2>");
    expect(html).toContain("hlth-bento");
    expect(html).not.toContain("Masa ciała</h2>");
  });

  it("widok wagi: trend, wykres i pomiary, bez opaski", () => {
    const html = render(<HealthPage section="weight" onSection={() => {}} />, FULL);
    expect(html).toMatch(/class="active"><input[^>]*checked=""[^>]*\/>Waga i start/);
    expect(html).toContain('class="card tone-blue"><h2>Masa ciała</h2>');
    expect(text(html)).toContain("78,6 kg−0,35 kg na tydzień");
    expect(html).toContain("Pomiary (1)");
    expect(html).not.toContain("hlth-bento");
    expect(html).not.toContain("hlth-sync");
  });
});

describe("pasek synchronizacji", () => {
  it("zwinięty: opis i skrót, bez tabeli", () => {
    const html = render(<SyncStrip />, FULL);
    expect(html).toContain('aria-expanded="false"');
    expect(html).toContain("Dane: dziś o");
    expect(html).toContain('class="tone-ok"');
    expect(html).toContain('href="shortcuts://run-shortcut?name=BarbellOS%20Sync"');
    expect(html).not.toContain("<table");
    expect(html).not.toContain("Odśwież");
  });

  it("rozwinięty: tabela typów i odświeżanie", () => {
    const html = render(<SyncStrip startOpen />, FULL);
    expect(html).toContain('aria-expanded="true"');
    expect(html).toContain("Dane z Apple Health");
    expect(html).toContain("suma dnia");
    expect(html).toContain("Odśwież");
  });

  it("bez danych mówi to wprost", () => {
    expect(render(<SyncStrip />, EMPTY)).toContain("Jeszcze bez danych");
    const html = render(<SyncStrip startOpen />, EMPTY);
    expect(html).toContain("Serwer nie dostał jeszcze żadnych danych");
    expect(html).not.toContain("<table");
  });
});

describe("karta regeneracji", () => {
  const card = (over: Partial<HealthRecovery>) =>
    render(<HealthPage section="band" onSection={() => {}} />, { ...FULL, recovery: { ...RECOVERY, ...over } });

  it("poświata idzie za stanem, a bez oceny jej nie ma", () => {
    expect(card({ state: "green" })).toContain("hlth-hero tone-green");
    expect(card({ state: "yellow" })).toContain("hlth-hero tone-yellow");
    expect(card({ state: "red" })).toContain("hlth-hero tone-red");
    for (const state of ["collecting", "no_data"] as const) {
      expect(card({ state })).toContain('class="card hlth-hero"');
    }
    expect(card({ state: "collecting", collected: 5 })).toContain("5 / 14 nocy");
  });

  it("trzy pomiary: odbiegający jest nazwany, nieoceniony zbiera dane", () => {
    const html = card({});
    const tiles = [...html.matchAll(/<li[^>]*>.*?<\/li>/g)].map((m) => text(m[0]));
    expect(tiles).toEqual([
      "Sen7 h 05 minzwykle 7 h 20 min",
      "HRV41 mszwykle 60 msodbiega od normy",
      "Tętno52/minzbieram",
    ]);
    expect(text(html)).toContain("1/2 w normie");
  });

  it("noce są zwinięte", () => {
    expect(card({})).toContain("<details><summary>Ostatnie noce</summary>");
  });
});

describe("kafelki i panel szczegółów", () => {
  it("na początku otwarte jest tętno z ostatniego dnia z pomiarem", () => {
    const html = render(<BandBento />, FULL);
    expect(pressed(html)).toEqual(["Tętno"]);
    expect(panels(html)).toEqual(["Tętno w ciągu dnia"]);
    expect(html).toContain("Wczoraj");
    expect(html).toContain("o 17:30");
    expect(html).toContain("Godzina po godzinie");
    expect(text(html)).toContain("71/minmax 141");
  });

  it.each<[TileKey, string, string, string]>([
    ["heart", "Tętno", "Tętno w ciągu dnia", "Najwyżej"],
    ["steps", "Kroki", "Kroki", "średnio z 20 dni, liczy się do planu kalorii"],
    ["spo2", "Saturacja", "Saturacja", "Najniższa"],
    ["energy", "Aktywne", "Energia aktywna", "nie zmieniają celu kalorii"],
  ])("wybrany kafelek %s pokazuje tylko swój panel", (start, name, title, detail) => {
    const html = render(<BandBento start={start} />, FULL);
    expect(pressed(html)).toEqual([name]);
    expect(panels(html)).toEqual([title]);
    expect(html).toContain(detail);
  });

  it("zwinięty panel znika, kafelki zostają", () => {
    const html = render(<BandBento start={null} />, FULL);
    expect(pressed(html)).toEqual([]);
    expect(panels(html)).toEqual([]);
    expect(html.match(/aria-pressed="false"/g)).toHaveLength(4);
    expect(text(html)).toContain("5120śr. 11 300");
    expect(text(html)).toContain("min. 92%");
    expect(text(html)).toContain("612 kcalpoza celem kcal");
  });

  it("bez tętna otwiera się pierwszy kafelek z danymi", () => {
    const html = render(<BandBento />, { ...EMPTY, steps: STEPS });
    expect(panels(html)).toEqual(["Kroki"]);
    expect(html).not.toContain("Kafelki wypełnią się");
  });

  it("bez żadnych danych: kreski i jedna podpowiedź o skrócie, żadnego panelu", () => {
    const html = render(<BandBento />, EMPTY);
    expect(html.match(/hlth-figure">–</g)).toHaveLength(4);
    expect(panels(html)).toEqual([]);
    expect(html).toContain("BarbellOS Sync");
    expect(html).not.toContain("<table");
    expect(text(html)).not.toMatch(/\b0\b/);
  });

  it("kafelek bez danych otwiera panel ze zdaniem zamiast pustej tabeli", () => {
    const html = render(<BandBento start="spo2" />, { ...FULL, vitals: EMPTY.vitals });
    expect(html).toContain("Brak pomiarów saturacji z ostatnich 7 dni");
    expect(html).not.toContain("<table");
  });

  it("dopóki dane się wczytują, nie twierdzi, że ich nie ma", () => {
    const html = render(<BandBento />, {});
    expect(html).toContain("Wczytywanie…");
    expect(html).not.toContain("Kafelki wypełnią się");
    expect(panels(html)).toEqual([]);
  });
});
