import { useCallback, useEffect, useState } from "react";

export type Theme = "dark" | "light";
const KEY = "iv.theme";

/** Dark is the default; a stored choice wins. Storage can be blocked, so every access is guarded. */
export function readTheme(): Theme {
  try {
    const v = window.localStorage.getItem(KEY);
    if (v === "light" || v === "dark") return v;
  } catch {
    /* storage blocked: fall through to the default */
  }
  return "dark";
}

export function applyTheme(theme: Theme): void {
  const root = document.documentElement;
  // switch with transitions off for one frame: otherwise every colour animates at once and looks glitchy
  root.classList.add("theme-switching");
  root.dataset.theme = theme;
  window.requestAnimationFrame(() => window.requestAnimationFrame(() => root.classList.remove("theme-switching")));
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", theme === "dark" ? "#090a0d" : "#f6f7f9");
}

export function useTheme(): { theme: Theme; toggle: () => void } {
  const [theme, setTheme] = useState<Theme>(() => readTheme());
  useEffect(() => applyTheme(theme), [theme]);
  const toggle = useCallback(() => {
    setTheme((current) => {
      const next: Theme = current === "dark" ? "light" : "dark";
      try {
        window.localStorage.setItem(KEY, next);
      } catch {
        /* the choice then lasts for this visit only */
      }
      return next;
    });
  }, []);
  return { theme, toggle };
}
