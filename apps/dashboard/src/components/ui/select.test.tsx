import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";

import { Select } from "./select";

const ITEMS = [
  { value: "lead", label: "Responsable" },
  { value: "specialist", label: "Spécialiste" },
];

it("Select : clavier, valeur choisie, formulaire, et aucune balise <style>", async () => {
  const onValueChange = vi.fn();
  const { container } = render(
    <form>
      <Select
        aria-label="Niveau"
        name="niveau"
        items={ITEMS}
        onValueChange={onValueChange}
      />
    </form>,
  );
  const select = screen.getByRole("combobox", { name: "Niveau" });
  expect(select).toHaveTextContent("Choisir…");

  select.focus();
  fireEvent.keyDown(select, { key: "ArrowDown" });
  const option = await screen.findByRole("option", { name: "Responsable" });
  await waitFor(() => expect(option).toHaveFocus());
  // CSP : sans CSPProvider, Base UI ajoute ici une balise <style>.
  expect(document.querySelector("style")).toBeNull();

  fireEvent.keyDown(option, { key: "Enter" });
  await waitFor(() => expect(select).toHaveTextContent("Responsable"));
  expect(onValueChange).toHaveBeenCalledExactlyOnceWith("lead");
  expect(new FormData(container.querySelector("form")!).get("niveau")).toBe(
    "lead",
  );
});

it("Select : désactivée, elle ne s'ouvre pas", () => {
  render(<Select aria-label="Niveau" items={ITEMS} disabled />);
  const select = screen.getByRole("combobox", { name: "Niveau" });

  fireEvent.click(select);
  expect(select).toBeDisabled();
  expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
});
