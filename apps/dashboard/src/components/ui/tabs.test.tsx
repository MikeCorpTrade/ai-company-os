import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, it } from "vitest";

import { Tab, TabPanel, Tabs, TabsList } from "./tabs";

it("Tabs : groupe nommé, flèches pour se déplacer, activation explicite", async () => {
  render(
    <Tabs defaultValue="profil">
      <TabsList label="Sections de l'agent">
        <Tab value="profil">Profil</Tab>
        <Tab value="historique">Historique</Tab>
      </TabsList>
      <TabPanel value="profil">Contenu du profil</TabPanel>
      <TabPanel value="historique">Contenu de l&apos;historique</TabPanel>
    </Tabs>,
  );
  expect(
    screen.getByRole("tablist", { name: "Sections de l'agent" }),
  ).toBeInTheDocument();
  const profile = screen.getByRole("tab", { name: "Profil" });
  const history = screen.getByRole("tab", { name: "Historique" });
  expect(profile).toHaveAttribute("aria-selected", "true");
  expect(screen.getByRole("tabpanel", { name: "Profil" })).toBeVisible();

  profile.focus();
  fireEvent.keyDown(profile, { key: "ArrowRight" });
  await waitFor(() => expect(history).toHaveFocus());
  expect(profile).toHaveAttribute("aria-selected", "true");

  fireEvent.click(history);
  expect(history).toHaveAttribute("aria-selected", "true");
  expect(
    await screen.findByRole("tabpanel", { name: "Historique" }),
  ).toHaveTextContent("Contenu de l'historique");
});
