import { afterEach, describe, expect, it } from "vitest";

import {
  parseThemePreference,
  saveThemePreference,
  serializeThemeCookie,
  themeClassName,
} from "./theme";

afterEach(() => {
  document.documentElement.className = "";
  document.cookie = "aicos-theme=; Path=/; Max-Age=0";
});

describe("parseThemePreference", () => {
  it.each(["light", "dark", "system"])("accepte %s", (value) => {
    expect(parseThemePreference(value)).toBe(value);
  });

  it.each([
    undefined,
    null,
    "",
    "DARK",
    " dark",
    "dark light",
    "bleu",
    'dark"><script>',
    "toString",
    0,
  ])("ramène %j à « système »", (value) => {
    expect(parseThemePreference(value)).toBe("system");
  });
});

describe("themeClassName", () => {
  it("force le clair ou le sombre et laisse le CSS suivre le système", () => {
    expect(themeClassName("light")).toBe("light");
    expect(themeClassName("dark")).toBe("dark");
    expect(themeClassName("system")).toBeUndefined();
  });
});

describe("serializeThemeCookie", () => {
  it("limite le cookie au site et le garde un an", () => {
    expect(serializeThemeCookie("dark", false)).toBe(
      "aicos-theme=dark; Path=/; Max-Age=31536000; SameSite=Lax",
    );
  });

  it("ajoute Secure en HTTPS", () => {
    expect(serializeThemeCookie("light", true)).toMatch(/; Secure$/);
  });
});

describe("saveThemePreference", () => {
  it("remplace la classe de <html> sans toucher aux autres et écrit le cookie", () => {
    const root = document.documentElement;
    root.className = "autre light";

    saveThemePreference("dark");
    expect(root.className).toBe("autre dark");
    expect(document.cookie).toBe("aicos-theme=dark");

    saveThemePreference("system");
    expect(root.className).toBe("autre");
    expect(document.cookie).toBe("aicos-theme=system");
  });
});
