import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { NAVIGATION_ROUTES } from "@/lib/routes";

import { AppShell } from "./app-shell";
import { ErrorMessage } from "./error-message";

const navigation = vi.hoisted(() => ({ pathname: "/" }));
vi.mock("next/navigation", () => ({ usePathname: () => navigation.pathname }));

beforeEach(() => {
  navigation.pathname = "/";
});

describe("AppShell", () => {
  it("place le contenu dans l'unique main, cible du lien d'évitement", () => {
    render(<AppShell theme="system">Contenu</AppShell>);

    const main = screen.getByRole("main");
    expect(main).toHaveTextContent("Contenu");
    expect(main).toHaveAttribute("tabindex", "-1");
    expect(
      screen.getByRole("link", { name: "Aller au contenu" }),
    ).toHaveAttribute("href", `#${main.id}`);
  });

  it("garde le sélecteur de thème, avec la préférence du serveur", () => {
    render(<AppShell theme="dark">Contenu</AppShell>);

    const group = screen.getByRole("group", { name: "Thème" });
    expect(within(group).getByRole("radio", { name: "Sombre" })).toBeChecked();
  });

  it("n'affiche que les routes livrées et indique la route active", () => {
    render(<AppShell theme="system">Contenu</AppShell>);

    const menu = screen.getByRole("navigation", {
      name: "Navigation principale",
    });
    const links = within(menu).getAllByRole("link");
    expect(links.map((link) => link.getAttribute("href"))).toEqual(
      NAVIGATION_ROUTES.map(({ href }) => href),
    );
    expect(
      within(menu).getByRole("link", { current: "page" }),
    ).toHaveAccessibleName("Vue d'ensemble");
  });

  it("garde « Agents » actif sur la fiche d'un agent", () => {
    navigation.pathname = "/agents/xyz";
    render(<AppShell theme="system">Contenu</AppShell>);

    expect(screen.getByRole("link", { current: "page" })).toHaveAccessibleName(
      "Agents",
    );
  });

  it("n'indique aucune route active sur une adresse inconnue", () => {
    navigation.pathname = "/absent";
    render(<AppShell theme="system">Contenu</AppShell>);

    expect(
      screen.queryByRole("link", { current: "page" }),
    ).not.toBeInTheDocument();
  });
});

describe("ErrorMessage", () => {
  it("annonce l'erreur sans son détail et permet de réessayer", () => {
    const retry = vi.fn();
    const error = Object.assign(new Error("http://api:8000 refusé"), {
      digest: "123456",
    });
    render(<ErrorMessage error={error} retry={retry} />);

    const alert = screen.getByRole("alert");
    expect(
      within(alert).getByRole("heading", { level: 1 }),
    ).toHaveAccessibleName("Une erreur est survenue");
    expect(alert).toHaveTextContent("Référence : 123456");
    expect(alert).not.toHaveTextContent("api:8000");

    fireEvent.click(within(alert).getByRole("button", { name: "Réessayer" }));
    expect(retry).toHaveBeenCalledOnce();
  });

  it("accepte une valeur qui n'est pas une Error", () => {
    render(<ErrorMessage error="détail interne" retry={() => {}} />);

    expect(screen.getByRole("alert")).not.toHaveTextContent(
      /détail interne|Référence/,
    );
  });
});
