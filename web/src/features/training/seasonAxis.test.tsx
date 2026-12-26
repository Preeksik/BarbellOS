import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { TrainingMode, TrainingSeason, TrainingWeek, TrainingWeekSummary } from "../../lib/api";
import { toIsoDay } from "../../lib/diary";
import { trainingSeasonKey, trainingWeekKey } from "../../lib/offline";
import { TrainingPage } from "./TrainingPage";

const summary = (index: number, plate: number): TrainingWeekSummary => ({
  index,
  n: index + 1,
  key: `t0${index + 1}`,
  block_name: "Akumulacja",
  plate,
  label: null,
  start: "2026-12-21",
  end: "2026-12-27",
  repeat_of: null,
  done: 0,
  total: 4,
});

const week: TrainingWeek = {
  index: 1,
  n: 2,
  key: "t02",
  block_name: "Akumulacja",
  focus: null,
  start: "2026-12-21",
  end: "2026-12-27",
  repeat_of: null,
  phase: 1,
  tm: { S: 200, B: 130, D: 230 },
  banner: null,
  sessions: [],
  gyms: [],
};

function session(mode: TrainingMode | undefined, loaded = true): string {
  const data: TrainingSeason = {
    plan_name: "Plan testowy",
    mode,
    headline: null,
    countdowns: [],
    position: { week: 1, day: 0, rest: false },
    current_week: 1,
    weeks: [summary(0, 10), summary(1, 20), summary(2, 25)],
  };
  const client = new QueryClient();
  client.setQueryData(trainingSeasonKey(toIsoDay(new Date())), data);
  if (loaded) client.setQueryData(trainingWeekKey(1), week);
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <TrainingPage />
    </QueryClientProvider>,
  );
}

describe("gryf z tygodniami na górze Sesji", () => {
  it("plan trójbojowy: nad nagłówkiem tygodnia, z wybranym i bieżącym tygodniem", () => {
    for (const mode of ["powerlifting", undefined] as const) {
      const html = session(mode);
      const axis = html.indexOf('aria-label="Tygodnie sezonu"');
      expect(axis).toBeGreaterThan(-1);
      expect(axis).toBeLessThan(html.indexOf('class="wkhead"'));
      expect(html.match(/class="plate /g)).toHaveLength(3);
      expect(html).toMatch(/class="plate p20 sel now[^>]*aria-label="Tydzień 2,[^"]*, bieżący[^>]*aria-pressed="true"/);
    }
  });

  it("zostaje na ekranie, gdy wybrany tydzień dopiero się wczytuje", () => {
    const html = session("powerlifting", false);
    expect(html).toContain('aria-label="Tygodnie sezonu"');
    expect(html).not.toContain('class="wkhead"');
  });

  it("plan ogólny nie ma krążków w Sesji", () => {
    const html = session("general");
    expect(html).toContain('class="wkhead"');
    expect(html).not.toContain("Tygodnie sezonu");
    expect(html).not.toContain("Tygodnie planu");
  });
});
