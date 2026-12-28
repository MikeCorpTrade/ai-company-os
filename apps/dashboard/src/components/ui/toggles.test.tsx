/** Case à cocher et interrupteur : même contrat, rôles différents. */
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { Checkbox } from "./checkbox";
import { Switch } from "./switch";

describe.each([
  ["checkbox", Checkbox],
  ["switch", Switch],
] as const)("%s", (role, Control) => {
  it("est nommé, décrit, et bascule au clic sur son étiquette", () => {
    const onCheckedChange = vi.fn();
    render(
      <Control
        label="Agent actif"
        description="Reçoit des tâches."
        onCheckedChange={onCheckedChange}
      />,
    );
    const control = screen.getByRole(role, { name: "Agent actif" });
    expect(control).toHaveAccessibleDescription("Reçoit des tâches.");
    expect(control).not.toBeChecked();

    fireEvent.click(screen.getByText("Agent actif"));
    expect(control).toBeChecked();
    expect(onCheckedChange.mock.calls[0]?.[0]).toBe(true);
  });

  it("envoie sa valeur avec le formulaire", () => {
    const { container } = render(
      <form>
        <Control label="Agent actif" name="actif" defaultChecked />
      </form>,
    );

    expect(new FormData(container.querySelector("form")!).get("actif")).toBe(
      "on",
    );
  });

  it("ne bascule pas quand il est désactivé", () => {
    render(<Control label="Agent actif" disabled />);
    const control = screen.getByRole(role, { name: "Agent actif" });

    fireEvent.click(control);
    expect(control).toHaveAttribute("aria-disabled", "true");
    expect(control).not.toBeChecked();
  });
});
