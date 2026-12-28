import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { ThemeSwitcher } from "./theme-switcher";

afterEach(() => {
  document.documentElement.className = "";
  document.cookie = "aicos-theme=; Path=/; Max-Age=0";
});

describe("ThemeSwitcher", () => {
  it("expose un groupe nommé de trois boutons radio natifs", () => {
    render(<ThemeSwitcher initialTheme="system" />);

    const group = screen.getByRole("group", { name: "Thème" });
    expect(within(group).getAllByRole("radio")).toHaveLength(3);
    for (const name of ["Clair", "Sombre", "Système"]) {
      const radio = within(group).getByRole("radio", { name });
      expect(radio).toBeInstanceOf(HTMLInputElement);
    }
  });

  it("coche la préférence reçue du serveur", () => {
    render(<ThemeSwitcher initialTheme="dark" />);

    expect(screen.getByRole("radio", { name: "Sombre" })).toBeChecked();
    expect(screen.getByRole("radio", { name: "Clair" })).not.toBeChecked();
    expect(screen.getByRole("radio", { name: "Système" })).not.toBeChecked();
  });

  it("applique et enregistre le choix", () => {
    render(<ThemeSwitcher initialTheme="system" />);

    fireEvent.click(screen.getByRole("radio", { name: "Sombre" }));
    expect(screen.getByRole("radio", { name: "Sombre" })).toBeChecked();
    expect(document.documentElement).toHaveClass("dark");
    expect(document.cookie).toBe("aicos-theme=dark");

    fireEvent.click(screen.getByRole("radio", { name: "Système" }));
    expect(document.documentElement).not.toHaveClass("dark");
    expect(document.cookie).toBe("aicos-theme=system");
  });
});
