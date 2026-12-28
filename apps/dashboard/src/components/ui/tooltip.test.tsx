import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, it } from "vitest";

import { Button } from "./button";
import { Tooltip } from "./tooltip";

it("Tooltip : nomme le bouton, s'affiche au focus et se ferme avec Échap", async () => {
  render(
    <Tooltip label="Actualiser">
      <Button size="icon">
        <svg aria-hidden="true" />
      </Button>
    </Tooltip>,
  );
  // Le nom ne dépend pas de l'affichage de l'infobulle.
  const button = screen.getByRole("button", { name: "Actualiser" });
  expect(screen.queryByText("Actualiser")).not.toBeInTheDocument();

  fireEvent.keyDown(document.body, { key: "Tab" });
  fireEvent.focus(button);
  expect(await screen.findByText("Actualiser")).toBeInTheDocument();

  fireEvent.keyDown(button, { key: "Escape" });
  await waitFor(() =>
    expect(screen.queryByText("Actualiser")).not.toBeInTheDocument(),
  );
});
