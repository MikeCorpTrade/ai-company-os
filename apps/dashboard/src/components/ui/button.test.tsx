import { readFileSync } from "node:fs";
import { join } from "node:path";

import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { Button } from "./button";
import { buttonClassName } from "./button-style";

describe("Button", () => {
  it("est un bouton simple par défaut, et envoie un formulaire sur demande", () => {
    render(
      <>
        <Button>Annuler</Button>
        <Button type="submit">Enregistrer</Button>
      </>,
    );

    expect(screen.getByRole("button", { name: "Annuler" })).toHaveAttribute(
      "type",
      "button",
    );
    expect(screen.getByRole("button", { name: "Enregistrer" })).toHaveAttribute(
      "type",
      "submit",
    );
  });

  it("ignore les clics quand il est désactivé", () => {
    const onClick = vi.fn();
    render(
      <Button disabled onClick={onClick}>
        Enregistrer
      </Button>,
    );

    fireEvent.click(screen.getByRole("button"));
    expect(screen.getByRole("button")).toBeDisabled();
    expect(onClick).not.toHaveBeenCalled();
  });

  it("en cours : garde son nom et le focus, mais n'agit pas et n'envoie rien", () => {
    const onClick = vi.fn();
    const onSubmit = vi.fn((event: React.FormEvent) => event.preventDefault());
    render(
      <form onSubmit={onSubmit}>
        <Button type="submit" loading onClick={onClick}>
          Enregistrer
        </Button>
      </form>,
    );
    const button = screen.getByRole("button", { name: "Enregistrer" });

    button.focus();
    fireEvent.click(button);
    expect(button).toHaveFocus();
    expect(button).toHaveAttribute("aria-busy", "true");
    expect(button).toHaveAttribute("aria-disabled", "true");
    expect(onClick).not.toHaveBeenCalled();
    expect(onSubmit).not.toHaveBeenCalled();
  });

  // Sinon, `<DialogTrigger render={<Button />}>Ouvrir` perd son texte dans un Server Component.
  it("reste un composant client", () => {
    const source = readFileSync(
      join(import.meta.dirname, "button.tsx"),
      "utf8",
    );

    expect(source).toMatch(/^"use client";/);
  });

  it("prête son apparence à un lien", () => {
    expect(buttonClassName({ variant: "outline" })).toContain("border-input");
    expect(buttonClassName({ size: "icon" })).toContain("size-9");
  });
});
