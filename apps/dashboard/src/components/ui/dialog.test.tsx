import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, it } from "vitest";

import { Button } from "./button";
import { Dialog, DialogClose, DialogContent, DialogTrigger } from "./dialog";

it("Dialog : nommé et décrit, focus sur le contenu, fermé par Échap ou un bouton", async () => {
  render(
    <Dialog>
      <DialogTrigger render={<Button />}>Ouvrir</DialogTrigger>
      <DialogContent
        title="Créer une tâche"
        description="Elle rejoindra la liste."
        footer={<DialogClose render={<Button />}>Annuler</DialogClose>}
      >
        <input aria-label="Titre" />
      </DialogContent>
    </Dialog>,
  );
  const trigger = screen.getByRole("button", { name: "Ouvrir" });
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

  trigger.focus();
  fireEvent.click(trigger);
  const dialog = await screen.findByRole("dialog", { name: "Créer une tâche" });
  expect(dialog).toHaveAccessibleDescription("Elle rejoindra la liste.");
  expect(screen.getByRole("button", { name: "Fermer" })).toBeInTheDocument();
  await waitFor(() =>
    expect(screen.getByRole("textbox", { name: "Titre" })).toHaveFocus(),
  );

  fireEvent.keyDown(document.activeElement!, { key: "Escape" });
  await waitFor(() => expect(dialog).not.toBeInTheDocument());
  await waitFor(() => expect(trigger).toHaveFocus());

  fireEvent.click(trigger);
  fireEvent.click(await screen.findByRole("button", { name: "Annuler" }));
  await waitFor(() =>
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument(),
  );
});
