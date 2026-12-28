import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ConfirmDialog } from "./confirm-dialog";

function setup(props: Partial<React.ComponentProps<typeof ConfirmDialog>>) {
  const onConfirm = vi.fn();
  const onOpenChange = vi.fn();
  render(
    <ConfirmDialog
      open
      onOpenChange={onOpenChange}
      title="Supprimer l'agent ?"
      description="Son historique est conservé."
      confirmLabel="Supprimer l'agent"
      onConfirm={onConfirm}
      {...props}
    />,
  );
  return { onConfirm, onOpenChange };
}

const escape = () =>
  fireEvent.keyDown(screen.getByRole("alertdialog"), { key: "Escape" });

describe("ConfirmDialog", () => {
  it("est nommé, décrit et place le focus sur le choix sans risque", async () => {
    const { onConfirm, onOpenChange } = setup({ destructive: true });

    const dialog = screen.getByRole("alertdialog", {
      name: "Supprimer l'agent ?",
    });
    expect(dialog).toHaveAccessibleDescription("Son historique est conservé.");
    const cancel = screen.getByRole("button", { name: "Annuler" });
    await waitFor(() => expect(cancel).toHaveFocus());

    fireEvent.click(cancel);
    expect(onOpenChange).toHaveBeenLastCalledWith(false);
    escape();
    expect(onOpenChange).toHaveBeenCalledTimes(2);
    expect(onConfirm).not.toHaveBeenCalled();
  });

  it("place le focus sur le champ demandé, s'il y en a un", async () => {
    setup({ children: <input aria-label="Motif" /> });

    await waitFor(() =>
      expect(screen.getByRole("textbox", { name: "Motif" })).toHaveFocus(),
    );
  });

  it("confirme sans se fermer : c'est l'appelant qui décide", () => {
    const { onConfirm, onOpenChange } = setup({});

    fireEvent.click(screen.getByRole("button", { name: "Supprimer l'agent" }));
    expect(onConfirm).toHaveBeenCalledOnce();
    expect(onOpenChange).not.toHaveBeenCalled();
  });

  it("en cours : ni seconde confirmation, ni fermeture", () => {
    const { onConfirm, onOpenChange } = setup({ loading: true });

    fireEvent.click(screen.getByRole("button", { name: "Supprimer l'agent" }));
    fireEvent.click(screen.getByRole("button", { name: "Annuler" }));
    escape();
    expect(onConfirm).not.toHaveBeenCalled();
    expect(onOpenChange).not.toHaveBeenCalled();
  });

  it("annonce un échec", () => {
    setup({ error: "La suppression a échoué." });

    expect(screen.getByRole("alert")).toHaveTextContent(
      "La suppression a échoué.",
    );
  });
});
