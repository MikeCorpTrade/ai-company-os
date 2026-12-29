import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as actions from "@/app/agents/actions";
import type { CatalogModel, ModelConfig, Permission } from "@/lib/api";

import { AgentModelSettings } from "./agent-model-settings";
import { LifecycleActions } from "./lifecycle-actions";
import { PermissionForm } from "./permission-form";
import { PermissionList } from "./permission-list";

vi.mock("@/app/agents/actions", () => ({
  changeAgentStateAction: vi.fn(),
  grantPermissionAction: vi.fn(),
  revokePermissionAction: vi.fn(),
  chooseModelAction: vi.fn(),
}));

const ID = "01890a5d-ac96-774b-bcce-b302099a8057";
const OTHER_ID = "01890a5d-ac96-774b-bcce-b302099a8058";
const ok = { status: "ok", value: ID } as const;
const refusal = (code: string, field?: string) =>
  ({
    status: "refused",
    code,
    fields: field ? [{ field, message: "motif de l'API" }] : [],
  }) as const;
const type = (name: RegExp, value: string) =>
  fireEvent.change(screen.getByRole("textbox", { name }), {
    target: { value },
  });
const choose = (name: RegExp, value: string) =>
  fireEvent.change(screen.getByRole("combobox", { name }), {
    target: { value },
  });
const click = (name: string) =>
  fireEvent.click(screen.getByRole("button", { name }));

beforeEach(() => {
  vi.resetAllMocks();
});

describe("LifecycleActions", () => {
  it("désactive avec un motif, puis propose de réactiver", async () => {
    vi.mocked(actions.changeAgentStateAction).mockResolvedValue(ok);
    const { rerender } = render(
      <LifecycleActions agentId={ID} state="active" />,
    );
    expect(
      screen.queryByRole("button", { name: "Réactiver" }),
    ).not.toBeInTheDocument();

    click("Désactiver");
    const dialog = screen.getByRole("alertdialog");
    expect(dialog).toHaveAccessibleDescription(/pourrez le réactiver/);
    expect(actions.changeAgentStateAction).not.toHaveBeenCalled();
    type(/^Motif/, "En pause.");
    click("Désactiver l'agent");
    await waitFor(() => expect(dialog).not.toBeInTheDocument());
    expect(actions.changeAgentStateAction).toHaveBeenCalledWith(
      ID,
      "disable",
      "En pause.",
    );

    // Le résultat n'est annoncé qu'avec l'état rendu par l'API.
    expect(screen.queryByText(/maintenant désactivé/)).not.toBeInTheDocument();
    rerender(<LifecycleActions agentId={ID} state="disabled" />);
    expect(screen.getByText(/maintenant désactivé/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Réactiver" })).toBeEnabled();
  });

  it("suppression refusée : dit pourquoi et garde le motif", async () => {
    vi.mocked(actions.changeAgentStateAction).mockResolvedValue(
      refusal("agent_has_subordinates"),
    );
    render(<LifecycleActions agentId={ID} state="disabled" />);

    click("Supprimer");
    expect(screen.getByRole("alertdialog")).toHaveAccessibleDescription(
      /définitive/,
    );
    type(/^Motif/, "Plus utile.");
    click("Supprimer l'agent");

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /supervise d'autres.*leur superviseur/,
    );
    expect(screen.getByRole("textbox", { name: /^Motif/ })).toHaveValue(
      "Plus utile.",
    );
  });

  it("un motif et une erreur annulés ne reviennent pas", async () => {
    vi.mocked(actions.changeAgentStateAction).mockResolvedValue(
      refusal("validation_error", "reason"),
    );
    render(<LifecycleActions agentId={ID} state="active" />);
    click("Supprimer");
    type(/^Motif/, "Plus utile.");
    click("Supprimer l'agent");
    await screen.findByRole("alert");
    expect(
      screen.getByRole("textbox", { name: /^Motif/ }),
    ).toHaveAccessibleDescription(/motif de l'API/);
    click("Annuler");
    await waitFor(() =>
      expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument(),
    );

    click("Désactiver");
    expect(screen.getByRole("textbox", { name: /^Motif/ })).toHaveValue("");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("agent supprimé : aucune action", () => {
    render(<LifecycleActions agentId={ID} state="deleted" />);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});

const permission: Permission = {
  id: OTHER_ID,
  capability: "tasks.read",
  businessUnit: "ventes",
  grantedBy: "ceo-local",
  grantedAt: "2026-01-02T03:04:05Z",
  grantReason: "<b>Besoin</b>",
  revokedAt: null,
  revokeReason: null,
};

describe("PermissionList", () => {
  const list = (permissions: Permission[]) => (
    <PermissionList
      agentId={ID}
      permissions={permissions}
      descriptions={{ "tasks.read": "Lire les tâches." }}
    />
  );

  it("révoque la permission choisie, puis le confirme", async () => {
    vi.mocked(actions.revokePermissionAction).mockResolvedValue(ok);
    const { rerender } = render(list([permission]));
    expect(screen.getByText("<b>Besoin</b>")).toBeInTheDocument();

    click("Révoquer tasks.read dans ventes");
    expect(screen.getByRole("alertdialog")).toHaveAccessibleDescription(
      /tasks\.read dans ventes/,
    );
    type(/^Motif/, "Fini.");
    click("Révoquer la permission");
    await screen.findByText("Permission révoquée : tasks.read dans ventes.");
    expect(actions.revokePermissionAction).toHaveBeenCalledWith(
      ID,
      OTHER_ID,
      "Fini.",
    );

    rerender(list([]));
    expect(screen.getByText("Aucune permission")).toBeInTheDocument();
    expect(screen.getByText(/^Permission révoquée/)).toBeInTheDocument();
  });

  it("historique : montre le motif, sans bouton, même hors catalogue", () => {
    render(
      list([
        {
          ...permission,
          capability: "ancienne",
          revokedAt: permission.grantedAt,
          revokeReason: "Fini.",
        },
      ]),
    );
    expect(screen.getByText("Révoquée")).toBeInTheDocument();
    expect(screen.getByText(/Fini\./)).toBeInTheDocument();
    expect(screen.getByText(/Absente du catalogue/)).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});

describe("PermissionForm", () => {
  const setup = () =>
    render(
      <PermissionForm
        agentId={ID}
        capabilities={[
          { id: "tasks.read", description: "Lire les tâches.", risk: "low" },
        ]}
      />,
    );

  it("accorde une permission, vide le formulaire et le confirme", async () => {
    vi.mocked(actions.grantPermissionAction).mockResolvedValue(ok);
    setup();
    expect(
      screen.getByRole("option", { name: /tasks\.read.*risque faible/ }),
    ).toBeInTheDocument();
    choose(/^Capacité/, "tasks.read");
    type(/^Business Unit/, "ventes");
    type(/^Motif/, "Besoin.");
    click("Accorder la permission");

    await waitFor(() =>
      expect(screen.getByText("Permission accordée.")).toHaveFocus(),
    );
    expect(actions.grantPermissionAction).toHaveBeenCalledWith(ID, {
      capability: "tasks.read",
      business_unit: "ventes",
      reason: "Besoin.",
    });
    expect(screen.getByRole("textbox", { name: /^Motif/ })).toHaveValue("");
    expect(screen.getByRole("button")).toBeEnabled();
  });

  it("refus : cible le champ et garde la saisie", async () => {
    vi.mocked(actions.grantPermissionAction).mockResolvedValue(
      refusal("validation_error", "business_unit"),
    );
    setup();
    type(/^Business Unit/, "Non Valide");
    click("Accorder la permission");

    const unit = screen.getByRole("textbox", { name: /^Business Unit/ });
    await waitFor(() => expect(unit).toHaveFocus());
    expect(unit).toHaveValue("Non Valide");
    expect(screen.queryByText("Permission accordée.")).not.toBeInTheDocument();
  });
});

describe("AgentModelSettings", () => {
  const model: CatalogModel = {
    id: ID,
    provider: "local",
    code: "essai",
    maxOutputTokens: 4096,
    state: "available",
  };
  const paid: CatalogModel = {
    ...model,
    id: OTHER_ID,
    code: "cher",
    state: "paid_refused",
  };
  const config: ModelConfig = {
    modelId: OTHER_ID,
    provider: "local",
    model: "cher",
    temperature: 0.7,
    maxOutputTokens: null,
    author: "ceo-local",
    createdAt: "2026-01-02T03:04:05Z",
  };
  const setup = (
    models: CatalogModel[],
    current: { config: ModelConfig | null; state: CatalogModel["state"] },
  ) =>
    render(
      <AgentModelSettings
        agentId={ID}
        current={{ status: "ok", value: current }}
        models={{ status: "ok", value: models }}
      />,
    );

  it("catalogue vide : l'explique, sans formulaire", () => {
    setup([], { config: null, state: "not_configured" });
    expect(screen.getByText("Aucun modèle choisi.")).toBeInTheDocument();
    expect(screen.getByText("Aucun modèle utilisable")).toBeInTheDocument();
    expect(screen.queryByRole("form")).not.toBeInTheDocument();
  });

  it("ne propose jamais un modèle refusé, même s'il est déjà choisi", () => {
    setup([model, paid], { config, state: "paid_refused" });
    expect(screen.getByText(/pas utilisable/)).toBeInTheDocument();
    expect(screen.getByText(/Température : 0,7\./)).toBeInTheDocument();
    expect(screen.getByText(/cher : Payant, refusé/)).toBeInTheDocument();
    expect(screen.getByRole("combobox")).toHaveValue("");
    expect(
      screen.queryByRole("option", { name: /cher/ }),
    ).not.toBeInTheDocument();
  });

  it.each([
    ["0,7", " 200 ", { temperature: 0.7, max_output_tokens: 200 }],
    ["", "", { temperature: null, max_output_tokens: null }],
    // Illisible : c'est l'API qui refuse, sur le bon champ.
    ["chaud", "0", { temperature: "chaud", max_output_tokens: 0 }],
  ])("envoie les paramètres %j et %j", async (temperature, tokens, sent) => {
    vi.mocked(actions.chooseModelAction).mockResolvedValue(ok);
    setup([model], { config: null, state: "not_configured" });
    choose(/^Modèle/, ID);
    type(/^Température/, temperature);
    type(/^Longueur/, tokens);
    click("Enregistrer le modèle");

    await waitFor(() =>
      expect(screen.getByText("Modèle enregistré.")).toHaveFocus(),
    );
    expect(actions.chooseModelAction).toHaveBeenCalledWith(ID, {
      model_id: ID,
      ...sent,
    });
  });

  it("aucun modèle choisi : le champ est omis, et l'API le réclame", async () => {
    vi.mocked(actions.chooseModelAction).mockResolvedValue(
      refusal("validation_error", "model_id"),
    );
    setup([model], { config: null, state: "not_configured" });
    click("Enregistrer le modèle");
    await waitFor(() => expect(screen.getByRole("combobox")).toHaveFocus());
    expect(actions.chooseModelAction).toHaveBeenCalledWith(ID, {
      temperature: null,
      max_output_tokens: null,
    });
  });

  it("API en panne : ne prétend pas qu'aucun modèle n'est choisi", () => {
    render(
      <AgentModelSettings
        agentId={ID}
        current={{ status: "ok", value: { config, state: "available" } }}
        models={{ status: "unavailable", reason: "délai dépassé" }}
      />,
    );
    expect(screen.getByText(/est indisponible/)).toBeInTheDocument();
    expect(screen.getByText(/délai dépassé/)).toBeInTheDocument();
  });
});
