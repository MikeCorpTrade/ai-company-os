import { render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { LEVEL_LABELS, STATUS_TEXTS } from "@/lib/agents";
import type { Agent } from "@/lib/api";

import { AgentFilters } from "./agent-filters";
import { AgentList } from "./agent-list";
import { AgentProfile } from "./agent-profile";

vi.mock("@/app/agents/actions", () => ({ changeAgentStateAction: vi.fn() }));

const ID = "01890a5d-ac96-774b-bcce-b302099a8057";
const SUPERVISOR_ID = "01890a5d-ac96-774b-bcce-b302099a8058";
const agent: Agent = {
  id: ID,
  name: "Nom",
  jobTitle: "Fonction",
  department: null,
  level: "lead",
  description: "Texte",
  responsibilities: [],
  objectives: ["Un", "Un"],
  supervisorId: null,
  activeInstructionVersionId: null,
  status: "blocked",
  version: 3,
  createdAt: "2026-01-02T03:04:05Z",
  updatedAt: "2026-01-02T03:04:05Z",
  state: "active",
  disabledAt: null,
  disabledReason: null,
  deletedAt: null,
  deletedReason: null,
};
const deleted = {
  state: "deleted",
  deletedAt: "2026-01-03T00:00:00Z",
  deletedReason: "Plus utile.",
} as const;

it("chaque statut et chaque niveau a son propre libellé", () => {
  const statuses = Object.values(STATUS_TEXTS).map(({ label }) => label);
  expect(new Set(statuses).size).toBe(7);
  expect(new Set(Object.values(LEVEL_LABELS)).size).toBe(3);
});

describe("AgentFilters", () => {
  it("reprend les filtres de l'URL, sans le curseur", () => {
    render(
      <AgentFilters
        params={{
          search: "abc",
          status: "idle",
          include_deleted: "true",
          cursor: ID,
        }}
      />,
    );

    expect(screen.getByRole("search")).toHaveFormValues({
      search: "abc",
      status: "idle",
      level: "",
      department: "",
      include_deleted: true,
    });
    expect(screen.queryByDisplayValue(ID)).not.toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "Effacer les filtres" }),
    ).toHaveAttribute("href", "/agents");
  });
});

describe("AgentList", () => {
  it("affiche chaque agent, avec un lien vers sa fiche", () => {
    render(
      <AgentList
        params={{}}
        result={{
          status: "ok",
          agents: [{ ...agent, ...deleted }],
          nextCursor: null,
        }}
      />,
    );

    const row = screen.getByRole("row", { name: /Nom.*supprimé/ });
    expect(within(row).getByRole("link", { name: "Nom" })).toHaveAttribute(
      "href",
      `/agents/${ID}`,
    );
    expect(row).toHaveTextContent("Non renseigné");
    expect(row).toHaveTextContent("Responsable");
    expect(row).toHaveTextContent("Bloqué");
    expect(screen.queryByRole("navigation")).not.toBeInTheDocument();
  });

  it("garde les filtres en changeant de page", () => {
    render(
      <AgentList
        params={{ level: "lead", cursor: ID }}
        result={{ status: "ok", agents: [agent], nextCursor: SUPERVISOR_ID }}
      />,
    );

    expect(screen.getByRole("link", { name: "Page suivante" })).toHaveAttribute(
      "href",
      `/agents?level=lead&cursor=${SUPERVISOR_ID}`,
    );
    expect(
      screen.getByRole("link", { name: "Revenir au début" }),
    ).toHaveAttribute("href", "/agents?level=lead");
  });

  it.each([
    [{}, "Aucun agent"],
    [{ search: "abc" }, "Aucun agent ne correspond"],
    [{ cursor: ID }, "Aucun agent sur cette page"],
  ])("liste vide avec %j : « %s »", (params, title) => {
    render(
      <AgentList
        params={params}
        result={{ status: "ok", agents: [], nextCursor: null }}
      />,
    );

    expect(
      screen.getByRole("heading", { level: 2, name: title }),
    ).toBeInTheDocument();
  });

  it("nomme les filtres refusés par l'API", () => {
    render(
      <AgentList
        params={{ status: "x", cursor: "y" }}
        result={{ status: "invalid", fields: ["status", "cursor"] }}
      />,
    );

    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent(/Statut/);
    expect(alert).toHaveTextContent(/Page demandée/);
  });

  it("API indisponible : donne le motif et permet de réessayer", () => {
    render(
      <AgentList
        params={{ level: "lead" }}
        result={{ status: "unavailable", reason: "délai dépassé" }}
      />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent("délai dépassé");
    expect(screen.getByRole("link", { name: "Réessayer" })).toHaveAttribute(
      "href",
      "/agents?level=lead",
    );
  });
});

describe("AgentProfile", () => {
  it("affiche le profil et dit ce qui n'est pas renseigné", () => {
    render(<AgentProfile agent={agent} supervisor={null} />);

    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Nom");
    const identity = screen.getByRole("region", { name: "Identité" });
    expect(identity).toHaveTextContent(/Superviseur\s*Aucun/);
    expect(identity).toHaveTextContent("2 janvier 2026");
    expect(
      screen.getByText("Aucune responsabilité renseignée."),
    ).toBeInTheDocument();
    expect(screen.getAllByRole("listitem")).toHaveLength(2);
    expect(screen.queryByText(/supprimé/)).not.toBeInTheDocument();
  });

  it("signale un agent et un superviseur supprimés", () => {
    render(
      <AgentProfile
        agent={{ ...agent, supervisorId: SUPERVISOR_ID, ...deleted }}
        supervisor={{
          status: "ok",
          agent: { ...agent, id: SUPERVISOR_ID, name: "Chef", ...deleted },
        }}
      />,
    );

    expect(screen.getByText("Cet agent est supprimé")).toBeInTheDocument();
    const link = screen.getByRole("link", { name: "Chef" });
    expect(link).toHaveAttribute("href", `/agents/${SUPERVISOR_ID}`);
    expect(link.parentElement).toHaveTextContent("Chef (supprimé)");
  });

  it("garde le lien du superviseur si son nom n'a pas pu être lu", () => {
    render(
      <AgentProfile
        agent={{ ...agent, supervisorId: SUPERVISOR_ID }}
        supervisor={{ status: "unavailable", reason: "délai dépassé" }}
      />,
    );

    expect(
      screen.getByRole("link", { name: /nom indisponible/ }),
    ).toHaveAttribute("href", `/agents/${SUPERVISOR_ID}`);
  });

  it("affiche les textes d'agents sans les interpréter", () => {
    const { container } = render(
      <AgentProfile
        agent={{ ...agent, description: "<img src=x>" }}
        supervisor={null}
      />,
    );

    expect(screen.getByText("<img src=x>")).toBeInTheDocument();
    expect(container.querySelector("img")).toBeNull();
  });
});
