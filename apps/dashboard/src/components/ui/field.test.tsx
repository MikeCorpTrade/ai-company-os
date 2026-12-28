import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Field } from "./field";
import { Input } from "./input";
import { Select } from "./select";
import { Textarea } from "./textarea";

describe("Field", () => {
  it("nomme le champ, sans attribut inutile", () => {
    render(<Field label="Nom">{(control) => <Input {...control} />}</Field>);

    const input = screen.getByRole("textbox", { name: "Nom" });
    expect(input).toBeValid();
    expect(input).not.toBeRequired();
    expect(input).not.toHaveAttribute("aria-describedby");
    expect(input).not.toHaveAttribute("aria-invalid");
  });

  it("relie l'erreur puis l'aide, et marque le champ invalide", () => {
    render(
      <Field label="Rôle" description="Une phrase courte." error="Trop long.">
        {(control) => <Textarea {...control} />}
      </Field>,
    );

    const textarea = screen.getByRole("textbox", { name: "Rôle" });
    expect(textarea).toHaveAccessibleDescription(
      "Trop long. Une phrase courte.",
    );
    expect(textarea).toHaveAttribute("aria-invalid", "true");
  });

  it("dit en toutes lettres qu'un champ est obligatoire", () => {
    render(
      <Field label="Nom" required>
        {(control) => <Input {...control} />}
      </Field>,
    );

    expect(
      screen.getByRole("textbox", { name: "Nom (obligatoire)" }),
    ).toBeRequired();
  });

  it("fonctionne aussi avec une liste de choix", () => {
    render(
      <Field label="Niveau" error="Choisissez un niveau.">
        {(control) => <Select {...control} items={[]} />}
      </Field>,
    );

    const select = screen.getByRole("combobox", { name: "Niveau" });
    expect(select).toHaveAccessibleDescription("Choisissez un niveau.");
    expect(select).toHaveAttribute("aria-invalid", "true");
  });

  it("affiche un texte non fiable sans l'interpréter", () => {
    const text = "<img src=x onerror=alert(1)>";
    const { container } = render(
      <Field label="Nom" error={text}>
        {(control) => <Input {...control} />}
      </Field>,
    );

    expect(screen.getByText(text)).toBeInTheDocument();
    expect(container.querySelector("img")).toBeNull();
  });
});
