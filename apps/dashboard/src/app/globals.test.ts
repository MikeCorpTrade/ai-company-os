/**
 * Contrastes WCAG 2.2 lus dans globals.css : texte 4,5:1 (1.4.3), composants et focus 3:1 (1.4.11).
 * Conversion oklch → sRGB avec les matrices d'OKLab, puis formule de contraste de WCAG.
 */
import { readdirSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { join } from "node:path";
import { compile } from "tailwindcss";
import { describe, expect, it } from "vitest";

const SRC_DIR = join(import.meta.dirname, "..");
const css = readFileSync(join(import.meta.dirname, "globals.css"), "utf8");

type Rgb = [number, number, number];
type Theme = "clair" | "sombre";

const COLOR = String.raw`oklch\(([\d.]+) ([\d.]+) ([\d.]+)\)`;
const TOKEN = new RegExp(
  String.raw`--([a-z-]+): light-dark\(\s*${COLOR},\s*${COLOR}\s*\);`,
  "g",
);

/** sRGB linéaire, sans bornage : une valeur hors de [0, 1] est hors gamut. */
function oklchToLinearRgb(l: number, c: number, h: number): Rgb {
  const a = c * Math.cos((h * Math.PI) / 180);
  const b = c * Math.sin((h * Math.PI) / 180);
  const L = (l + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const M = (l - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const S = (l - 0.0894841775 * a - 1.291485548 * b) ** 3;
  return [
    4.0767416621 * L - 3.3077115913 * M + 0.2309699292 * S,
    -1.2684380046 * L + 2.6097574011 * M - 0.3413193965 * S,
    -0.0041960863 * L - 0.7034186147 * M + 1.707614701 * S,
  ];
}

function luminance(rgb: Rgb): number {
  const [r, g, b] = rgb.map((v) => Math.min(1, Math.max(0, v))) as Rgb;
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: Rgb, b: Rgb): number {
  const x = luminance(a) + 0.05;
  const y = luminance(b) + 0.05;
  return Math.max(x / y, y / x);
}

const tokens = new Map<string, Record<Theme, Rgb>>();
for (const [, name, ...values] of css.matchAll(TOKEN)) {
  const [light, dark] = [values.slice(0, 3), values.slice(3, 6)].map(
    (channels) => oklchToLinearRgb(...(channels.map(Number) as Rgb)),
  ) as [Rgb, Rgb];
  tokens.set(name as string, { clair: light, sombre: dark });
}

function color(name: string, theme: Theme): Rgb {
  const token = tokens.get(name);
  if (!token) {
    throw new Error(`Token opaque absent de globals.css : ${name}`);
  }
  return token[theme];
}

const SURFACES = ["background", "card", "muted", "secondary", "accent"];
const STATES = ["destructive", "success", "warning", "info"];

type Pair = [color: string, background: string, minimum: number];

const PAIRS: Pair[] = [
  // Texte sur les surfaces, y compris une couleur d'état utilisée comme texte.
  ...["foreground", "muted-foreground", ...STATES].flatMap((text) =>
    SURFACES.map((bg): Pair => [text, bg, 4.5]),
  ),
  // Texte dédié sur son fond.
  ...["card", "primary", "secondary", "accent", ...STATES].map((bg): Pair => [
    `${bg}-foreground`,
    bg,
    4.5,
  ]),
  // Bordure de champ et anneau de focus.
  ...["input", "ring"].flatMap((ui) => SURFACES.map((bg): Pair => [ui, bg, 3])),
];

/** Seul token sans seuil : `border` est décoratif et semi-transparent en sombre. */
const DECORATIVE = ["border"];

function componentSources(): { path: string; source: string }[] {
  return readdirSync(SRC_DIR, { recursive: true, encoding: "utf8" })
    .filter((path) => path.endsWith(".tsx") && !path.endsWith(".test.tsx"))
    .map((path) => ({
      path,
      source: readFileSync(join(SRC_DIR, path), "utf8"),
    }));
}

describe("contrastes des tokens", () => {
  it("retrouve le témoin noir sur blanc (21:1)", () => {
    expect(
      contrast(oklchToLinearRgb(0, 0, 0), oklchToLinearRgb(1, 0, 0)),
    ).toBeCloseTo(21, 2);
  });

  it("couvre tous les tokens de couleur exposés à Tailwind", () => {
    const exposed = [...css.matchAll(/--color-([a-z-]+): var\(--\1\);/g)].map(
      (match) => match[1],
    );
    const tested = PAIRS.flatMap(([fg, bg]) => [fg, bg]);

    expect(exposed.length).toBeGreaterThan(0);
    expect(new Set([...tested, ...DECORATIVE])).toEqual(new Set(exposed));
  });

  describe.each<Theme>(["clair", "sombre"])("thème %s", (theme) => {
    it.each(PAIRS)("%s sur %s : au moins %s:1", (fg, bg, minimum) => {
      expect(
        contrast(color(fg, theme), color(bg, theme)),
      ).toBeGreaterThanOrEqual(minimum);
    });

    // Hors gamut, le navigateur change la couleur et le calcul ne vaut plus.
    it.each([...tokens.keys()])("%s est affichable en sRGB", (name) => {
      for (const channel of color(name, theme)) {
        expect(channel).toBeGreaterThanOrEqual(-0.002);
        expect(channel).toBeLessThanOrEqual(1.002);
      }
    });
  });
});

describe("usage des tokens", () => {
  it("n'affaiblit ni le focus ni la bordure de champ par une opacité", () => {
    expect(css).toMatch(/@apply border-border outline-ring;/);
    for (const { path, source } of componentSources()) {
      expect(source, path).not.toMatch(/-(?:ring|input)\/[\d[]/);
    }
  });

  it("ne laisse aucune couleur en dur dans les composants", () => {
    const hardCoded =
      /-(?:red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose|slate|gray|zinc|neutral|stone)-\d{2,3}\b|-(?:black|white)\b|#[\da-f]{3,8}\b|\b(?:rgb|hsl|oklch|lab)a?\(/i;

    const sources = componentSources();
    expect(sources.length).toBeGreaterThan(0);
    for (const { path, source } of sources) {
      expect(source, path).not.toMatch(hardCoded);
    }
  });
});

describe("variante dark", () => {
  it("suit la classe .dark et, sans choix, le réglage du système", async () => {
    const require = createRequire(import.meta.url);
    const { build } = await compile(css, {
      loadStylesheet: async () => {
        const path = require.resolve("tailwindcss/index.css");
        return { path, base: SRC_DIR, content: readFileSync(path, "utf8") };
      },
    });
    const output = build(["dark:hidden"]).replace(/\s+/g, " ");

    expect(output).toContain("hidden:where(.dark, .dark *) { display: none; }");
    expect(output).toContain(
      "@media (prefers-color-scheme: dark) { .dark\\:hidden:where(html:not(.light, .dark), html:not(.light, .dark) *) { display: none; }",
    );
  });
});
