import { describe, expect, it } from "vitest";
import css from "./styles.css?raw";
import builderCss from "./styles/builder.css?raw";
import healthCss from "./styles/health.css?raw";
import shellCss from "./styles/shell.css?raw";
import todayCss from "./styles/today.css?raw";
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

describe("style Zdrowia (krok 2 przebudowy, 26.12.2026)", () => {
  const rules = healthCss.replace(/\/\*[\s\S]*?\*\//g, "");

  it("mają własne klasy, których nie używa żaden ekran ani inny arkusz", () => {
    const own = selectorClasses(healthCss);
    expect(own.size).toBeGreaterThan(25);
    // Wspólne z rozmysłem: karta, przycisk i klasy koloru, zawsze z klasą `hlth-` obok.
    const allowed = new Set(["card", "button", "tone-ok", "tone-green", "tone-red", "tone-blue", "tone-yellow"]);
    expect([...own].filter((c) => !c.startsWith("hlth-") && !allowed.has(c))).toEqual([]);
    const selectors = rules.split("}").flatMap((block) => block.split("{").at(-2)?.split(",") ?? []);
    const loose = selectors.map((s) => s.trim()).filter((s) => s && !s.startsWith("@") && !s.includes(".hlth-"));
    expect(loose).toEqual([]);
    const elsewhere = new Set([css, trainingCss, builderCss, shellCss].flatMap((s) => [...selectorClasses(s)]));
    for (const [path, source] of Object.entries(sources)) {
      if (path.includes("/features/health/")) continue;
      for (const name of classNamesIn(source)) elsewhere.add(name);
    }
    expect([...own].filter((c) => c.startsWith("hlth-") && elsewhere.has(c))).toEqual([]);
  });

  it("biorą kolory tylko z tokenów i nie mają kolorowych krawędzi z lewej", () => {
    expect(rules).not.toMatch(/#[0-9a-f]{3,8}\b/i);
    expect(rules).not.toMatch(/rgba?\(|hsla?\(/);
    expect(rules).not.toMatch(/border-left\s*:/);
    const used = new Set([...rules.matchAll(/var\((--[\w-]+)/g)].map((m) => m[1]));
    const known = new Set([...css.matchAll(/(--[\w-]+):/g)].map((m) => m[1]));
    expect([...used].filter((name) => !known.has(name))).toEqual([]);
  });

  it("cele dotyku mają co najmniej 44 px, a siatka dwie równe kolumny", () => {
    for (const target of [".hlth-switch label", ".hlth-syncbar .button", "button.hlth-tile"]) {
      const block = rules.split("}").find((b) => b.split("{")[0].includes(target) && b.includes("min-height"));
      expect(Number(block?.match(/min-height:\s*(\d+)px/)?.[1]), target).toBeGreaterThanOrEqual(44);
    }
    expect(rules).toMatch(/\.hlth-bento\s*\{[^}]*grid-template-columns: repeat\(2, minmax\(0, 1fr\)\)/);
  });
});

describe("style „Dziś” (krok 3 przebudowy, 26.12.2026)", () => {
  const rules = todayCss.replace(/\/\*[\s\S]*?\*\//g, "");

  it("mają własne klasy, których nie używa żaden ekran ani inny arkusz", () => {
    const own = selectorClasses(todayCss);
    expect(own.size).toBeGreaterThan(30);
    // Wspólne z rozmysłem: karta, wiersz pola, błąd, pasek postępu i dwa kolory talerzy.
    const allowed = new Set(["card", "row", "error", "bar", "p5", "p2_5"]);
    expect([...own].filter((c) => !c.startsWith("today-") && !allowed.has(c))).toEqual([]);
    const selectors = rules.split("}").flatMap((block) => block.split("{").at(-2)?.split(",") ?? []);
    expect(selectors.map((s) => s.trim()).filter((s) => s && !s.includes(".today-"))).toEqual([]);
    const elsewhere = new Set(
      [css, trainingCss, builderCss, shellCss, healthCss].flatMap((s) => [...selectorClasses(s)]),
    );
    for (const [path, source] of Object.entries(sources)) {
      if (path.includes("/features/today/")) continue;
      for (const name of classNamesIn(source)) elsewhere.add(name);
    }
    expect([...own].filter((c) => c.startsWith("today-") && elsewhere.has(c))).toEqual([]);
  });

  it("biorą kolory tylko z tokenów i nie mają kolorowych krawędzi z lewej", () => {
    expect(rules).not.toMatch(/#[0-9a-f]{3,8}\b/i);
    expect(rules).not.toMatch(/rgba?\(|hsla?\(/);
    expect(rules).not.toMatch(/border-left\s*:/);
    const used = new Set([...rules.matchAll(/var\((--[\w-]+)/g)].map((m) => m[1]));
    const known = new Set([...(css + trainingCss + todayCss).matchAll(/(--[\w-]+):/g)].map((m) => m[1]));
    expect([...used].filter((name) => !known.has(name))).toEqual([]);
  });

  it("cele dotyku mają co najmniej 44 px, a kafelki dwie równe kolumny", () => {
    for (const [sheet, target] of [
      [rules, "button.today-tile"],
      [rules, "button.today-tap"],
      [css, ".segmented label"],
    ]) {
      const block = sheet.split("}").find((b) => b.split("{")[0].includes(target) && b.includes("min-height"));
      expect(Number(block?.match(/min-height:\s*(\d+)px/)?.[1]), target).toBeGreaterThanOrEqual(44);
    }
    expect(rules).toMatch(/\.today-pair\s*\{[^}]*grid-template-columns: repeat\(2, minmax\(0, 1fr\)\)/);
  });
});

describe("ekran zainstalowanej aplikacji na iOS (zgłoszenie z iPhone'a, 26.12.2026)", () => {
  const rules = css.replace(/\/\*[\s\S]*?\*\//g, "");

  it("pełną wysokość ma strona, bo tylko wtedy iOS rysuje do samego dołu", () => {
    expect(rules).toMatch(
      /@media \(display-mode: standalone\) \{\s*html,\s*body \{\s*height: 100vh;\s*\}\s*\}/,
    );
  });

  it("szkielet wypełnia okno i nie wychodzi poza nie, więc kapsuła zawsze jest cała", () => {
    const app = rules.match(/\n\.app \{([^}]*)\}/)![1];
    expect(app).toContain("position: fixed;");
    expect(app).toContain("inset: 0;");
    expect(rules).not.toMatch(/\.app \{[^}]*height:/);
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

  it("Zdrowie i „Dziś”: słowo stanu, nazwy kafelków i pomiar poza normą na poświacie", () => {
    const share = Math.max(parseFloat(t["--tone-glow"]), parseFloat(t["--tone-tint"])) / 100;
    const inks = { green: "--green", red: "--plate-red-text", blue: "--plate-blue-text", yellow: "--plate-yellow-text" };
    for (const [tone, ink] of Object.entries(inks)) {
      expect(css).toMatch(new RegExp(`\\.tone-${tone} \\{[^}]*--tone-ink: var\\(${ink}\\);`));
      const card = mix(c(tone === "green" ? "--green" : `--plate-${tone}`), c("--surface"), share);
      const well = mix(c("--bg"), card, 0.45);
      expect(contrast(c(ink), card), tone).toBeGreaterThanOrEqual(4.5);
      expect(contrast(c("--warn"), card), `${tone}: poza normą na „Dziś”`).toBeGreaterThanOrEqual(4.5);
      expect(contrast(c("--warn"), well), `${tone}: poza normą`).toBeGreaterThanOrEqual(4.5);
      expect(contrast(c("--muted"), well), `${tone}: opis pomiaru`).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("„Dziś”: nazwy makroskładników na karcie i nagłówek Coacha na poświacie", () => {
    for (const ink of ["--plate-red-text", "--plate-blue-text", "--plate-yellow-text"]) {
      expect(contrast(c(ink), c("--surface")), ink).toBeGreaterThanOrEqual(4.5);
    }
    const share = Math.max(parseFloat(t["--tone-glow"]), parseFloat(t["--tone-tint"])) / 100;
    expect(contrast(c("--ai"), mix(c("--ai"), c("--surface"), share))).toBeGreaterThanOrEqual(4.5);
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
