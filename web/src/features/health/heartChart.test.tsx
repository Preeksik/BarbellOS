import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { HeartChart } from "./HeartChart";

const day = (...minutes: number[]) =>
  renderToStaticMarkup(<HeartChart points={minutes.map((minute, i) => ({ minute, bpm: 60 + i }))} />);
const count = (html: string, part: string) => html.split(part).length - 1;

describe("wykres tętna", () => {
  it("krótka luka: jedno wypełnienie, przerywana kreska i jej objaśnienie", () => {
    const html = day(0, 10, 100, 110);
    expect(count(html, "<polygon")).toBe(1);
    expect(count(html, "<polyline")).toBe(2);
    expect(count(html, 'class="hlth-bridge"')).toBe(1);
    expect(html).toContain("Przerywana kreska: brak danych z opaski.");
  });

  it("zdjęta opaska: dwa wypełnienia bez łączenia", () => {
    const html = day(0, 10, 200, 210);
    expect(count(html, "<polygon")).toBe(2);
    expect(html).not.toContain("hlth-bridge");
    expect(html).not.toContain("Przerywana");
  });

  it("ciągły pomiar i samotny punkt", () => {
    expect(day(0, 10, 20)).not.toContain("Przerywana");
    expect(count(day(0), "<circle")).toBe(1);
    expect(count(day(0, 60, 120), "<circle")).toBe(3);
  });
});
