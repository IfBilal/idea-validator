import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(join(__dirname, "../src/styles.css"), "utf8");
// the theme tokens live in two blocks: `:root[data-theme="light"] {...}` and `:root, :root[data-theme="dark"] {...}`
const block = (opener: string): string => {
  const start = css.indexOf(opener);
  if (start < 0) throw new Error(`token block ${opener} not found`);
  return css.slice(start, css.indexOf("}", start));
};
const light = block(':root[data-theme="light"] {');
const dark = block(':root[data-theme="dark"] {');

const token = (block: string, name: string): string => {
  const m = new RegExp(`--${name}:\\s*(#[0-9a-fA-F]{6})`).exec(block);
  if (!m?.[1]) throw new Error(`token --${name} not found`);
  return m[1];
};

function lum(hex: string): number {
  const c = [1, 3, 5].map((i) => Number.parseInt(hex.slice(i, i + 2), 16) / 255).map((x) => (x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0]! + 0.7152 * c[1]! + 0.0722 * c[2]!;
}
const ratio = (a: string, b: string) => {
  const [hi, lo] = [lum(a), lum(b)].sort((x, y) => y - x);
  return (hi! + 0.05) / (lo! + 0.05);
};

// Tailwind palette values used for coloured text (amber-700, amber-400, red-700, red-300)
const TEXT_ON_LIGHT = { "amber-700": "#b45309", "red-700": "#b91c1c" };
const TEXT_ON_DARK = { "amber-400": "#fbbf24", "red-300": "#fca5a5" };
const VERDICT_TOKENS = ["go", "pivot", "nogo", "insufficient"];

describe("colour contrast of the theme tokens", () => {
  for (const [mode, block, texts] of [
    ["light", light, TEXT_ON_LIGHT],
    ["dark", dark, TEXT_ON_DARK],
  ] as const) {
    const bg = token(block, "bg");
    it(`${mode}: text tokens and warning/error text are at least 4.5:1`, () => {
      for (const name of ["fg", "muted", "accent", ...VERDICT_TOKENS]) expect(ratio(token(block, name), bg), name).toBeGreaterThanOrEqual(4.5);
      expect(ratio(token(block, "accent-fg"), token(block, "accent")), "button text").toBeGreaterThanOrEqual(4.5);
      for (const [name, hex] of Object.entries(texts)) expect(ratio(hex, bg), name).toBeGreaterThanOrEqual(4.5);
    });
    it(`${mode}: input borders are at least 3:1 against the page`, () => {
      expect(ratio(token(block, "border-input"), bg)).toBeGreaterThanOrEqual(3);
    });
  }

  it("no source file uses the low-contrast amber-600 / red-600 text", () => {
    const walk = (dir: string): string[] => readdirSync(dir).flatMap((f) => (statSync(join(dir, f)).isDirectory() ? walk(join(dir, f)) : [join(dir, f)]));
    for (const file of walk(join(__dirname, "../src")).filter((f) => /\.tsx?$/.test(f))) {
      expect(readFileSync(file, "utf8"), file).not.toMatch(/text-(amber|red)-600/);
    }
  });
});
