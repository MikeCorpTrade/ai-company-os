"use client";

import { useState } from "react";

import {
  saveThemePreference,
  THEME_PREFERENCES,
  type ThemePreference,
} from "@/lib/theme";

const LABELS: Record<ThemePreference, string> = {
  light: "Clair",
  dark: "Sombre",
  system: "Système",
};

type ThemeSwitcherProps = {
  /** Préférence lue par le serveur dans le cookie. */
  initialTheme: ThemePreference;
};

/** Boutons radio natifs : flèches du clavier, nom et état accessibles sans code en plus. */
export function ThemeSwitcher({ initialTheme }: ThemeSwitcherProps) {
  const [selected, setSelected] = useState(initialTheme);

  function select(theme: ThemePreference) {
    setSelected(theme);
    saveThemePreference(theme);
  }

  return (
    <fieldset>
      <legend className="mb-1 text-sm text-muted-foreground">Thème</legend>
      <div className="flex flex-wrap gap-1">
        {THEME_PREFERENCES.map((theme) => (
          <label
            key={theme}
            className="flex min-h-8 cursor-pointer items-center gap-2 rounded-md border px-3 text-sm has-checked:bg-accent has-checked:text-accent-foreground has-focus-visible:outline-2 has-focus-visible:outline-offset-2"
          >
            <input
              type="radio"
              name="theme"
              value={theme}
              checked={selected === theme}
              onChange={() => select(theme)}
              className="accent-primary outline-none"
            />
            {LABELS[theme]}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
