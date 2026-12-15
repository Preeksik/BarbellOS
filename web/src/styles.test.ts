import { describe, expect, it } from "vitest";
import css from "./styles.css?raw";
import builderCss from "./styles/builder.css?raw";
import trainingCss from "./styles/training.css?raw";

// Regresja z 26.11.2026: style treningu definiowały globalne `.plates` (rząd talerzy),
// a Dieta ma `goals plates` (paski B/W/T). Ekran Diety się rozjechał. Style nowego ekranu
// nie mogą nadpisywać klas, których używa inny ekran. Od 14.12.2026 style Treningu są
// w osobnym pliku `styles/training.css`, więc cały ten plik podlega tej regule.

const TRAINING_MARKER = "/* ---------- etap 4: trening";

// Klasy wspólne celowo (karty, pola, stany przycisków), w treningu zawsze z inną klasą.
const SHARED = new Set([
  "card",
  "muted",
  "error",
  "link",
  "chips",
  "daynav",
  "status",
  "ok",
  "on",
  "sel",
  "done",
  "active",
  "full",
  "now",
]);

const sources = import.meta.glob("./**/*.tsx", {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;

/** Nazwy klas z atrybutów `className` (dosłowne teksty, także w warunkach i szablonach). */
function classNamesIn(source: string): Set<string> {
  const names = new Set<string>();
  for (const match of source.matchAll(/className=(?:"([^"]*)"|\{([^}]*)\})/g)) {
    const raw = match[1] ?? match[2] ?? "";
    const literals = match[1] != null ? [raw] : [...raw.matchAll(/["'`]([^"'`]*)["'`]/g)].map((m) => m[1]);
    for (const literal of literals) {
      for (const token of literal.replace(/\$\{[^}]*\}?/g, " ").split(/\s+/)) {
        if (/^[a-z][\w-]*$/i.test(token)) names.add(token);
      }
    }
  }
  return names;
}

/** Klasy z selektorów arkusza (przed „{”), bez komentarzy i wartości właściwości. */
function selectorClasses(sheet: string): Set<string> {
  const selectors = sheet
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .split("}")
    .map((block) => block.split("{")[0]);
  return new Set(selectors.flatMap((s) => [...s.matchAll(/\.([a-z][\w-]*)/gi)].map((m) => m[1])));
}

describe("style ekranu treningu", () => {
  it("są w osobnym pliku, a nie we wspólnym styles.css", () => {
    expect(trainingCss.startsWith(TRAINING_MARKER)).toBe(true);
    expect(css).not.toContain(TRAINING_MARKER);
    expect(css).not.toMatch(/\.ex\s*\{|\.extop|\.barplates|\.axis\b/);
  });

  it("nie nadpisują klas używanych na innych ekranach", () => {
    // Tylko selektory (przed „{"), bez wartości właściwości.
    const selectors = trainingCss
      .replace(/\/\*[\s\S]*?\*\//g, "")
      .split("}")
      .map((block) => block.split("{")[0]);
    const trainingClasses = new Set(
      selectors.flatMap((s) => [...s.matchAll(/\.([a-z][\w-]*)/gi)].map((m) => m[1])),
    );
    const elsewhere = new Set<string>();
    for (const [path, source] of Object.entries(sources)) {
      if (path.includes("/features/training/")) continue;
      for (const name of classNamesIn(source)) elsewhere.add(name);
    }
    const clashes = [...trainingClasses].filter((c) => elsewhere.has(c) && !SHARED.has(c));
    expect(clashes).toEqual([]);
  });

  it("używają tokenów OLED zamiast obrysów i kolorowych krawędzi z „Kredy”", () => {
    // Kolorowa krawędź karty (np. `border-left: 4px`) i wyblakłe zrobione ćwiczenie zniknęły.
    expect(trainingCss).not.toMatch(/border-left\s*:/);
    expect(trainingCss).not.toMatch(/\.ex\.done\s*\{[^}]*opacity/);
    // Cienkie podziały mają kolor `--line`; `--border` zostaje tylko w pustym kółku kroku analizy.
    const borders = [...trainingCss.matchAll(/border(?:-top|-bottom)?\s*:\s*[^;]*var\(--border\)/g)];
    expect(borders.map((m) => m[0])).toEqual(["border: 2px solid var(--border)"]);
  });
});

describe("style kreatora planu (etap 7, krok 2)", () => {
  it("są w osobnym pliku z własnym znacznikiem", () => {
    expect(builderCss.startsWith("/* ---------- etap 7, krok 2: kreator planu")).toBe(true);
    expect(css).not.toContain(".bmethod");
    expect(trainingCss).not.toContain(".bmethod");
  });

  it("nie nadpisują klas innych ekranów ani klas Treningu", () => {
    const elsewhere = new Set<string>();
    for (const [path, source] of Object.entries(sources)) {
      if (path.includes("/features/training/builder/")) continue;
      for (const name of classNamesIn(source)) elsewhere.add(name);
    }
    for (const name of selectorClasses(trainingCss)) elsewhere.add(name);
    // Wspólne klasy bazowe (pasek postępu, link) zawsze z klasą kreatora obok.
    const allowed = new Set([...SHARED, "bar"]);
    const clashes = [...selectorClasses(builderCss)].filter((c) => elsewhere.has(c) && !allowed.has(c));
    expect(clashes).toEqual([]);
  });

  it("biorą kolory tylko z tokenów OLED", () => {
    const rules = builderCss.replace(/\/\*[\s\S]*?\*\//g, "");
    expect(rules).not.toMatch(/#[0-9a-f]{3,8}\b/i);
    expect(rules).not.toMatch(/rgba?\(|hsla?\(/);
    expect(rules).not.toMatch(/border-left\s*:/);
    for (const token of ["--green", "--ai", "--surface", "--on-chalk"]) expect(rules).toContain(`var(${token})`);
  });

  it("mają cele dotyku co najmniej 44 px", () => {
    const heights = [...builderCss.matchAll(/min-height:\s*(\d+)px/g)].map((m) => Number(m[1]));
    expect(heights.length).toBeGreaterThan(5);
    expect(heights.filter((h) => h < 44)).toEqual([]);
  });
});
