import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Weight, WeightEntry } from "../../lib/api";
import { WEIGHT_KEY } from "../../lib/offline";
import { watchDay } from "../../lib/useToday";
import { Body } from "./TodayPage";

const TODAY = "2026-12-25";

function card(entries: WeightEntry[] | null, trend: number | null = null): string {
  const client = new QueryClient();
  if (entries) {
    const data: Weight = { entries, trend_kg: trend, rate_week: null, start: null };
    client.setQueryData(WEIGHT_KEY, data);
  }
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <Body today={TODAY} onOpen={() => {}} />
    </QueryClientProvider>,
  );
}

const entry = (date: string, kg: number, source: WeightEntry["source"]): WeightEntry => ({
  date,
  kg,
  source,
  trend: kg,
});

describe("waga na „Dziś”", () => {
  it("nowe konto bez pomiarów i kroków widzi kartę z polem", () => {
    const html = card([]);
    expect(html).toContain("Dzisiejsza waga (kg)");
    expect(html).toContain("Zapisz");
    expect(html).not.toContain("today-body");
  });

  it("bez dzisiejszego ważenia: pole i ostatnie ważenie", () => {
    const html = card([entry("2026-12-24", 78.2, "manual")], 78.2);
    expect(html).toContain("<input");
    expect(html).toContain("Ostatnie ważenie: wczoraj, 78,2 kg");
  });

  it("po zapisaniu zostaje wartość z „Zmień”, bez powtórzenia pod trendem", () => {
    const html = card([entry(TODAY, 78.5, "manual")], 78.3);
    expect(html).toContain("78,5 kg");
    expect(html).toContain("Zmień");
    expect(html).not.toContain("<input");
    expect(html).not.toContain("Ostatnie ważenie");
    expect(html).not.toContain("wpisana");
  });

  it("dzisiejszy pomiar z Apple Zdrowie ma podane źródło", () => {
    const html = card([entry(TODAY, 78.5, "health")], 78.3);
    expect(html).toContain("Apple Zdrowie");
    expect(html).toContain("Zmień");
  });

  it("bez wczytanych danych karty nie ma: zapis nie miałby podglądu", () => {
    expect(card(null)).toBe("");
  });
});

describe("zmiana dnia przy otwartej aplikacji", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("sprawdza dzień po powrocie do aplikacji i co minutę, a po odpięciu przestaje", () => {
    vi.useFakeTimers();
    const page = new EventTarget();
    vi.stubGlobal("document", page);
    vi.stubGlobal(
      "window",
      Object.assign(new EventTarget(), { setInterval, clearInterval }),
    );
    const check = vi.fn();
    const stop = watchDay(check);
    page.dispatchEvent(new Event("visibilitychange"));
    expect(check).toHaveBeenCalledTimes(1);
    vi.advanceTimersByTime(60_000);
    expect(check).toHaveBeenCalledTimes(2);
    stop();
    page.dispatchEvent(new Event("visibilitychange"));
    vi.advanceTimersByTime(120_000);
    expect(check).toHaveBeenCalledTimes(2);
  });
});
