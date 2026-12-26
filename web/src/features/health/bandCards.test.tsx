import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { HeartDay, VitalsDay } from "../../lib/api";
import { shiftDay, toIsoDay } from "../../lib/diary";
import { BandCards } from "./BandCards";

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

function render(days: VitalsDay[], heart?: HeartDay): string {
  const client = new QueryClient();
  client.setQueryData(["health-vitals", TODAY], { days });
  if (heart) client.setQueryData(["health-heart", heart.date], heart);
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <BandCards />
    </QueryClientProvider>,
  );
}

describe("karty z opaski", () => {
  it("bez danych jest jedna linijka, bez pustych tabel", () => {
    const html = render([day(YESTERDAY), day(TODAY)]);
    expect(html).toContain("BarbellOS Sync");
    expect(html).not.toContain("<table");
    expect(html).not.toContain("<svg");
  });

  it("wykres otwiera się na ostatnim dniu z tętnem", () => {
    const html = render([day(YESTERDAY, { heart_avg: 71, heart_high: 141 }), day(TODAY)], HEART);
    expect(html).toContain("Wczoraj");
    expect(html).toContain("o 17:30");
    expect(html).toContain("<polyline");
    expect(html).toContain("Godzina po godzinie");
    expect(html).not.toContain("Saturacja i spalone");
  });

  it("saturacja i kalorie: brak to kreska, kalorie z zastrzeżeniem", () => {
    const html = render([
      day(YESTERDAY, { spo2_avg: 96, spo2_low: 92, energy_kcal: 612 }),
      day(TODAY),
    ]);
    expect(html).toContain("96%");
    expect(html).toContain("min. 92%");
    expect(html).toContain("612 kcal");
    expect(html).toContain("nie zmienia ona celu kalorii");
    expect(html).toContain("–");
    expect(html).not.toContain("<svg");
  });
});
