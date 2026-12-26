import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Coach, HealthRecovery, TrainingExercise, TrainingSeason, TrainingWeek, Weight } from "../../lib/api";
import { shiftDay, toIsoDay } from "../../lib/diary";
import {
  WEIGHT_KEY,
  coachQueryKey,
  diaryQueryKey,
  targetsQueryKey,
  trainingSeasonKey,
  trainingWeekKey,
} from "../../lib/offline";
import { TodayPage } from "./TodayPage";

// Prawdziwe karty, tylko z zapamiętanym `onOpen`: bez DOM-u to jedyny sposób na „stuknięcie”.
const taps = vi.hoisted(() => new Map<string, () => void>());
vi.mock("./TodayCard", async (original) => {
  const real = await original<typeof import("./TodayCard")>();
  return {
    TodayTile: (props: Parameters<typeof real.TodayTile>[0]) => {
      taps.set(props.title, props.onOpen);
      return real.TodayTile(props);
    },
    TodayCard: (props: Parameters<typeof real.TodayCard>[0]) => {
      taps.set(props.kind, props.onOpen);
      return real.TodayCard(props);
    },
  };
});

const TODAY = toIsoDay(new Date());
const YESTERDAY = shiftDay(TODAY, -1);

const RECOVERY: HealthRecovery = {
  state: "yellow",
  headline: "Jeden pomiar odbiega od Twojej normy.",
  signals: [
    { key: "sleep", name: "Sen", today: "7 h 05 min", usual: "7 h 20 min", flagged: false },
    { key: "hrv", name: "HRV", today: "41 ms", usual: "60 ms", flagged: true },
  ],
  collected: 20,
  needed: 14,
  nights: [],
};

const WEIGHT: Weight = {
  entries: [-3, -2, -1].map((n) => ({ date: shiftDay(TODAY, n), kg: 78.4, source: "manual", trend: 78.6 + n / 10 })),
  trend_kg: 78.3,
  rate_week: -0.35,
  start: null,
};

const SEASON = {
  plan_name: "Plan",
  position: { week: 2, day: 0, rest: false },
  countdowns: [
    { days: 9, label: "dni do testu" },
    { days: 28, label: "dni do zawodów" },
  ],
  weeks: [],
} as unknown as TrainingSeason;

const exercise = (over: Partial<TrainingExercise>) =>
  ({ name: "Przysiad", lift: "S", kind: "sets", tier: "main", sets: 4, reps: "4", rpe: "7", load: 145, plates: [25, 25, 10, 2.5], ...over }) as TrainingExercise;

const WEEK = {
  sessions: [
    {
      date: TODAY,
      status: "none",
      title: "Ciężki przysiad",
      minutes: 90,
      exercises: [
        exercise({}),
        exercise({ name: "Wyciskanie leżąc", lift: "B", load: null, plates: null }),
        exercise({ name: "Face pull", lift: null, tier: "acc", kind: "acc" }),
      ],
    },
  ],
} as unknown as TrainingWeek;

const coach = (over: Partial<Coach>): Coach => ({
  scope: "week",
  date: YESTERDAY,
  facts: [],
  note: null,
  share_health: false,
  ...over,
});

type Data = [readonly unknown[], unknown][];
const FULL: Data = [
  [["health-recovery", TODAY], RECOVERY],
  [WEIGHT_KEY, WEIGHT],
  [trainingSeasonKey(TODAY), SEASON],
  [trainingWeekKey(2), WEEK],
  [diaryQueryKey(TODAY), { totals: { kcal: 640, protein_g: 40, carbs_g: 80, fat_g: 20 } }],
  [
    targetsQueryKey(TODAY),
    {
      goals: { kcal: 990, protein_g: 160, carbs_g: 200, fat_g: 60 },
      kinds: { kcal: "target", protein_g: "min", carbs_g: "target", fat_g: "target" },
    },
  ],
  [coachQueryKey("week", YESTERDAY), coach({})],
];

const onOpen = vi.fn();
function render(more: Data = [], base: Data = FULL): string {
  const client = new QueryClient();
  for (const [key, value] of [...base, ...more]) client.setQueryData(key, value);
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <TodayPage onOpen={onOpen} />
    </QueryClientProvider>,
  ).replace(/\u00a0/g, " ");
}

const text = (html: string) => html.replace(/<[^>]*>/g, "");
const tile = (html: string, title: string) =>
  html.match(new RegExp(`<button[^>]*class="today-tile[^>]*><span class="today-head">${title}[\\s\\S]*?</button>`))![0];
const card = (html: string, kind: string) =>
  html.match(new RegExp(`<section class="card today-card today-${kind}[\\s\\S]*?</section>`))![0];

beforeEach(() => {
  taps.clear();
  onOpen.mockClear();
});

describe("„Dziś”: dokąd prowadzą karty", () => {
  it.each([
    ["Regeneracja", ["health", "band"]],
    ["Masa ciała", ["health", "weight"]],
    ["training", ["training"]],
    ["food", ["diet"]],
    ["coach", ["coach"]],
  ])("%s", (name, target) => {
    render();
    taps.get(name)!();
    expect(onOpen.mock.calls).toEqual([target]);
  });
});

describe("„Dziś”: para kafelków i waga", () => {
  it("nie powtarza tytułu z nagłówka aplikacji", () => {
    expect(render()).not.toMatch(/<h[12][^>]*>Dziś/);
  });

  it("regeneracja: stan z poświatą i pomiary, odbiegający oznaczony nie tylko kolorem", () => {
    const html = tile(render(), "Regeneracja");
    expect(html).toContain("today-tile tone-yellow");
    expect(text(html)).toContain("Uwaga");
    expect(text(html)).toContain("Sen7 h 05 min");
    expect(text(html)).toContain("!41 ms, odbiega od normy");
    expect(text(html)).toContain("Tętno–");
  });

  it("regeneracja bez oceny nie ma koloru", () => {
    const at = (over: Partial<HealthRecovery>) =>
      tile(render([[["health-recovery", TODAY], { ...RECOVERY, ...over }]]), "Regeneracja");
    expect(at({ state: "collecting", collected: 5 })).not.toContain("tone-");
    expect(at({ state: "collecting", collected: 5 })).toContain("5 / 14 nocy");
    expect(at({ state: "no_data" })).not.toContain("tone-");
    expect(at({ state: "collecting", collected: 0, signals: [] })).toContain("gdy opaska zbierze 14 nocy");
  });

  it("masa ciała: trend, tempo i mały wykres", () => {
    const html = tile(render(), "Masa ciała");
    expect(text(html)).toContain("78,3 kg−0,35 kg na tydzieńtrend z 7 dni");
    expect(html).toContain("today-spark");
  });

  it("wpis wagi jest pod kafelkami, na pełną szerokość, poza przyciskami", () => {
    const html = render();
    const weigh = html.indexOf('<section class="card today-weigh">');
    expect(weigh).toBeGreaterThan(html.lastIndexOf("today-tile"));
    expect(weigh).toBeLessThan(html.indexOf("today-training"));
    expect(html).toContain("Ostatnie ważenie: wczoraj, 78,4 kg");
  });

  it("zdanie o wadze na start tylko, gdy jest o czym mówić", () => {
    const start = (state: string) =>
      render([[WEIGHT_KEY, { ...WEIGHT, start: { state, message: "Do limitu zostało 1,2 kg." } }]]);
    expect(start("diet")).toContain("Do limitu zostało 1,2 kg.");
    expect(start("within")).not.toContain("Do limitu");
  });
});

describe("„Dziś”: trening", () => {
  it("tytuł sesji, odliczanie i talerze z planu", () => {
    const html = card(render(), "training");
    expect(text(html)).toContain("Dzisiejszy trening9 dni do testu");
    expect(html).toContain('<p class="today-big">Ciężki przysiad</p>');
    expect(html).toContain('aria-label="Na stronę: 25+25+10+2,5 /str."');
    expect([...html.matchAll(/<i class="(p[\d_]+)">/g)].map((m) => m[1])).toEqual(["p25", "p25", "p10", "p2_5"]);
    expect(text(html)).toContain("Pozostałe ćwiczenia: 1");
    expect(text(html)).toContain("28 dni do zawodów");
  });

  it("bój bez talerzy nie rysuje pustego gryfu", () => {
    expect(card(render(), "training").match(/today-plates/g)).toHaveLength(1);
  });

  it("konto bez planu dostaje zaproszenie do Treningu", () => {
    const html = render([[trainingSeasonKey(TODAY), { ...SEASON, plan_name: null, position: null, countdowns: [] }]]);
    expect(card(html, "training")).toContain("Ułóż pierwszy plan");
    taps.get("training")!();
    expect(onOpen).toHaveBeenCalledWith("training");
  });
});

describe("„Dziś”: jedzenie i Coach", () => {
  it("kalorie z celem i trzy makroskładniki", () => {
    const html = text(card(render(), "food"));
    expect(html).toContain("640 / 990 kcal");
    for (const part of ["Białko40 / 160 g", "Węgle80 / 200 g", "Tłuszcz20 / 60 g"]) expect(html).toContain(part);
  });

  it("Coach czyta ten sam tydzień, na którym się otwiera, i ma fioletową poświatę", () => {
    const html = render([
      [
        coachQueryKey("week", YESTERDAY),
        coach({ facts: [{ key: "a", area: "diet", kind: "warn", text: "Mało białka.", health: false }] }),
      ],
    ]);
    expect(card(html, "coach")).toContain("tone-ai");
    expect(card(html, "coach")).toContain("Mało białka.");
  });

  it("dopóki dane się wczytują, karty mówią to wprost i niczego nie udają", () => {
    const html = render([], []);
    expect(html.match(/Wczytywanie…/g)).toHaveLength(5);
    expect(html).not.toContain("Ułóż pierwszy plan");
    expect(html).not.toContain("today-weigh");
  });
});
