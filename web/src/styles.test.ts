import { describe, expect, it } from "vitest";
import css from "./styles.css?raw";
import builderCss from "./styles/builder.css?raw";
import shellCss from "./styles/shell.css?raw";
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

describe("style powłoki: nagłówek, menu, kapsuła (26.12.2026)", () => {
  const rules = shellCss.replace(/\/\*[\s\S]*?\*\//g, "");

  it("mają własne klasy, których nie używa żaden ekran ani inny arkusz", () => {
    const own = selectorClasses(shellCss);
    expect(own.size).toBeGreaterThan(15);
    // Wspólne z rozmysłem: szkielet, tytuł, stan aktywny i zwykły przycisk z klasą powłoki obok.
    const allowed = new Set(["app", "with-dock", "topbar", "topbar-end", "active", "pro", "button"]);
    expect([...own].filter((c) => !c.startsWith("shell-") && !allowed.has(c))).toEqual([]);
    const elsewhere = new Set([...selectorClasses(css), ...selectorClasses(trainingCss), ...selectorClasses(builderCss)]);
    for (const [path, source] of Object.entries(sources)) {
      if (path.includes("/features/shell/") || path.includes("App.")) continue;
      for (const name of classNamesIn(source)) elsewhere.add(name);
    }
    expect([...own].filter((c) => c.startsWith("shell-") && elsewhere.has(c))).toEqual([]);
    for (const name of ["pro", "active"]) expect(rules).not.toMatch(new RegExp(`(^|[},\\s])\\.${name}\\s*\\{`));
  });

  it("biorą kolory tylko z tokenów, a cele dotyku mają co najmniej 44 px", () => {
    expect(rules).not.toMatch(/#[0-9a-f]{3,8}\b/i);
    expect(rules).not.toMatch(/rgba?\(|hsla?\(/);
    const heights = [...rules.matchAll(/min-height:\s*(\d+)px/g)].map((m) => Number(m[1]));
    expect(heights.length).toBeGreaterThan(2);
    expect(heights.filter((h) => h < 44)).toEqual([]);
  });

  it("kapsuła szanuje dolną strefę iPhone'a i nie zasłania końca treści ani kreatora", () => {
    expect(rules).toContain("--dock-gap: calc(10px + env(safe-area-inset-bottom))");
    expect(rules).toMatch(/\.shell-dock\s*\{[^}]*bottom: var\(--dock-gap\)/);
    expect(rules).toMatch(/\.app\.with-dock\s*\{[^}]*--main-end: calc\(var\(--dock-gap\)/);
    expect(css).toMatch(/\nmain\s*\{[^}]*padding: 16px 20px var\(--main-end\)/);
    expect(builderCss).toMatch(/\.bfoot\s*\{[^}]*bottom: calc\(-1 \* var\(--main-end\)\)/);
  });
});

// ---------- kontrast ----------

type Rgb = [number, number, number];

/** Tokeny motywu: ciemne z `:root`, jasne nadpisują tylko swoje. */
function tokens(theme: "dark" | "light"): Record<string, string> {
  const read = (block: string) =>
    Object.fromEntries([...block.matchAll(/(--[\w-]+):\s*([^;]+);/g)].map((m) => [m[1], m[2].trim()]));
  const dark = read(css.match(/\n:root \{([\s\S]*?)\n\}/)![1]);
  const light = read(css.match(/\n:root\[data-theme="light"\] \{([\s\S]*?)\n\}/)![1]);
  return theme === "dark" ? dark : { ...dark, ...light };
}

const rgb = (hex: string): Rgb => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)) as Rgb;
const mix = (a: Rgb, b: Rgb, share: number) => a.map((v, i) => v * share + b[i] * (1 - share)) as Rgb;

function contrast(a: Rgb, b: Rgb): number {
  const lum = (c: Rgb) => {
    const [r, g, bl] = c.map((v) => (v / 255 <= 0.04045 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * bl;
  };
  const [hi, lo] = [lum(a), lum(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

describe.each(["dark", "light"] as const)("kontrast tekstu, motyw %s", (theme) => {
  const t = tokens(theme);
  const c = (name: string) => rgb(t[name]);

  it("nagłówek, menu i kapsuła: co najmniej 4,5:1", () => {
    // Najgorsze tło kapsuły: pod półprzezroczystą powierzchnią (86%) jest kolor tekstu.
    const dock = mix(c("--surface"), c("--text"), 0.86);
    const pairs: [string, Rgb, Rgb][] = [
      ["kapsuła, nieaktywna", c("--link"), dock],
      ["kapsuła, aktywna", c("--on-chalk"), c("--text")],
      ["pigułka w nagłówku", c("--chrome-muted"), c("--chrome-fill")],
      ["e-mail w menu", c("--chrome-muted"), c("--chrome")],
      ["plan Pro", c("--plate-yellow"), mix(c("--plate-yellow"), c("--chrome"), 0.16)],
      ["plan Free", c("--chrome-text"), c("--chrome-fill")],
      ["stan w menu", c("--muted"), c("--surface")],
      ["stan przy aktywnej pozycji", c("--link"), c("--surface-2")],
    ];
    expect(pairs.filter(([, fg, bg]) => contrast(fg, bg) < 4.5).map(([name]) => name)).toEqual([]);
  });

  it("poświaty kart nie zabierają kontrastu tekstowi", () => {
    const share = Math.max(parseFloat(t["--tone-glow"]), parseFloat(t["--tone-tint"])) / 100;
    for (const tone of ["--green", "--plate-red", "--plate-blue", "--plate-yellow", "--ai"]) {
      expect(css).toContain(`--tone: var(${tone});`);
      const card = mix(c(tone), c("--surface"), share);
      expect(contrast(c("--text"), card), tone).toBeGreaterThanOrEqual(4.5);
      expect(contrast(c("--muted"), card), tone).toBeGreaterThanOrEqual(4.5);
    }
  });
});
