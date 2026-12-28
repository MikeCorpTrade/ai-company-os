/**
 * Préférence de thème : clair, sombre ou système.
 *
 * Elle est gardée dans un cookie non sensible, lu par le serveur (src/app/layout.tsx) : la page
 * arrive déjà avec le bon thème, sans script en ligne ni flash au chargement.
 */

export const THEME_PREFERENCES = ["light", "dark", "system"] as const;

export type ThemePreference = (typeof THEME_PREFERENCES)[number];

export const THEME_COOKIE = "aicos-theme";

const ONE_YEAR_SECONDS = 60 * 60 * 24 * 365;

/** Le cookie vient du navigateur : toute valeur absente ou inconnue vaut « système ». */
export function parseThemePreference(value: unknown): ThemePreference {
  return THEME_PREFERENCES.find((theme) => theme === value) ?? "system";
}

/** Classe à poser sur <html> ; aucune pour « système », que le CSS suit seul. */
export function themeClassName(theme: ThemePreference): string | undefined {
  return theme === "system" ? undefined : theme;
}

/**
 * `HttpOnly` est impossible (le sélecteur écrit le cookie) et inutile (valeur non sensible).
 * `Secure` seulement en HTTPS : le dashboard local est servi en HTTP.
 */
export function serializeThemeCookie(
  theme: ThemePreference,
  secure: boolean,
): string {
  const attributes = `Path=/; Max-Age=${ONE_YEAR_SECONDS}; SameSite=Lax`;
  return `${THEME_COOKIE}=${theme}; ${attributes}${secure ? "; Secure" : ""}`;
}

/** Navigateur uniquement : applique le thème tout de suite et le garde pour les visites suivantes. */
export function saveThemePreference(theme: ThemePreference): void {
  const { classList } = document.documentElement;
  classList.remove("light", "dark");
  const className = themeClassName(theme);
  if (className) {
    classList.add(className);
  }
  document.cookie = serializeThemeCookie(
    theme,
    window.location.protocol === "https:",
  );
}
