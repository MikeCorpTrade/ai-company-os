import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";

import { Button } from "./button";
import {
  Menu,
  MenuContent,
  MenuItem,
  MenuLink,
  MenuSeparator,
  MenuTrigger,
} from "./menu";

it("Menu : clavier, action, lien et entrée indisponible", async () => {
  const onEdit = vi.fn();
  const onEnable = vi.fn();
  render(
    <Menu>
      <MenuTrigger render={<Button />}>Actions</MenuTrigger>
      <MenuContent>
        <MenuItem onClick={onEdit}>Modifier</MenuItem>
        <MenuItem disabled onClick={onEnable}>
          Réactiver
        </MenuItem>
        <MenuSeparator />
        <MenuLink href="/agents/1">Voir le profil</MenuLink>
      </MenuContent>
    </Menu>,
  );
  const trigger = screen.getByRole("button", { name: "Actions" });
  expect(trigger).toHaveAttribute("aria-haspopup", "menu");
  expect(trigger).toHaveAttribute("aria-expanded", "false");

  trigger.focus();
  fireEvent.keyDown(trigger, { key: "ArrowDown" });
  const edit = await screen.findByRole("menuitem", { name: "Modifier" });
  expect(trigger).toHaveAttribute("aria-expanded", "true");
  await waitFor(() => expect(edit).toHaveFocus());
  expect(
    screen.getByRole("menuitem", { name: "Voir le profil" }),
  ).toHaveAttribute("href", "/agents/1");

  const disabled = screen.getByRole("menuitem", { name: "Réactiver" });
  expect(disabled).toHaveAttribute("aria-disabled", "true");
  fireEvent.click(disabled);
  expect(onEnable).not.toHaveBeenCalled();

  fireEvent.click(edit);
  expect(onEdit).toHaveBeenCalledOnce();
  await waitFor(() =>
    expect(screen.queryByRole("menu")).not.toBeInTheDocument(),
  );
});
