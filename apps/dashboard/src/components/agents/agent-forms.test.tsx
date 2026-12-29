import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as actions from "@/app/agents/actions";
import type { Agent, WriteResult } from "@/lib/api";

import { AgentForm } from "./agent-form";
import { InstructionDiff } from "./instruction-diff";
import { InstructionForm } from "./instruction-form";
import { VersionActions } from "./version-actions";

const router = vi.hoisted(() => ({ replace: vi.fn(), push: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => router }));
vi.mock("@/app/agents/actions", () => ({
  createAgentAction: vi.fn(),
  updateAgentAction: vi.fn(),
  createInstructionsAction: vi.fn(),
  restoreInstructionsAction: vi.fn(),
  activateInstructionsAction: vi.fn(),
}));

const ID = "01890a5d-ac96-774b-bcce-b302099a8057";
const VERSION_ID = "01890a5d-ac96-774b-bcce-b302099a8058";
const ok = { status: "ok", value: ID } as const;
const agent: Agent = {
  id: ID,
  name: "Nom",
  jobTitle: "Fonction",
  department: null,
  level: "lead",
  description: "Une\r\ndeux",
  responsibilities: ["Un", "Deux"],
  objectives: [],
  supervisorId: null,
  activeInstructionVersionId: null,
  status: "idle",
  version: 3,
  createdAt: "2026-01-02T03:04:05Z",
  updatedAt: "2026-01-02T03:04:05Z",
  state: "active",
  disabledAt: null,
  disabledReason: null,
  deletedAt: null,
  deletedReason: null,
};

const refusal = (code: string, field?: string, message = "motif") =>
  ({
    status: "refused",
    code,
    fields: field ? [{ field, message }] : [],
  }) as const;
const field = (name: RegExp | string) => screen.getByRole("textbox", { name });
const type = (name: RegExp | string, value: string) =>
  fireEvent.change(field(name), { target: { value } });
const click = (name: string) =>
  fireEvent.click(screen.getByRole("button", { name }));
const form = (props: Partial<React.ComponentProps<typeof AgentForm>> = {}) =>
  render(<AgentForm supervisors={[]} supervisorsComplete {...props} />);

beforeEach(() => {
  vi.resetAllMocks();
});

describe("AgentForm", () => {
  it("crée l'agent, puis ouvre sa fiche", async () => {
    vi.mocked(actions.createAgentAction).mockResolvedValue(ok);
    form({ supervisors: [{ value: VERSION_ID, label: "Chef" }] });

    type(/^Nom/, "Nouveau");
    type(/^Fonction/, "Test");
    type(/^Description/, "Texte");
    fireEvent.change(screen.getByLabelText(/^Niveau/), {
      target: { value: "lead" },
    });
    fireEvent.change(screen.getByLabelText("Superviseur"), {
      target: { value: VERSION_ID },
    });
    click("Ajouter un objectif");
    expect(field("Objectif 1")).toHaveFocus();
    type("Objectif 1", "But");
    click("Créer l'agent");

    await waitFor(() =>
      expect(router.replace).toHaveBeenCalledWith(`/agents/${ID}`),
    );
    expect(actions.createAgentAction).toHaveBeenCalledWith({
      name: "Nouveau",
      job_title: "Test",
      department: null,
      level: "lead",
      description: "Texte",
      responsibilities: [],
      objectives: ["But"],
      supervisor_id: VERSION_ID,
    });
  });

  it("n'envoie que les champs modifiés, avec la version lue", async () => {
    vi.mocked(actions.updateAgentAction).mockResolvedValue(ok);
    form({ agent });

    type(/^Nom/, "Autre");
    click("Retirer : Responsabilité 1");
    expect(
      screen.getByRole("button", { name: "Ajouter une responsabilité" }),
    ).toHaveFocus();
    click("Enregistrer");

    await waitFor(() => expect(router.replace).toHaveBeenCalled());
    expect(actions.updateAgentAction).toHaveBeenCalledWith(ID, 3, {
      name: "Autre",
      responsibilities: ["Deux"],
    });
  });

  it("garde la version de départ si la page se rafraîchit", async () => {
    vi.mocked(actions.updateAgentAction).mockResolvedValue(ok);
    const { rerender } = form({ agent });
    rerender(
      <AgentForm
        agent={{ ...agent, version: 4, name: "Changé ailleurs" }}
        supervisors={[]}
        supervisorsComplete
      />,
    );
    type(/^Fonction/, "Autre");
    click("Enregistrer");

    await waitFor(() => expect(router.replace).toHaveBeenCalled());
    expect(actions.updateAgentAction).toHaveBeenCalledWith(ID, 3, {
      job_title: "Autre",
    });
  });

  it("relie l'erreur de l'API au champ et lui donne le focus", async () => {
    vi.mocked(actions.updateAgentAction).mockResolvedValue(
      refusal("validation_error", "responsibilities.1", "trop long"),
    );
    form({ agent });
    click("Enregistrer");

    const item = field("Responsabilité 2");
    await waitFor(() => expect(item).toHaveFocus());
    expect(item).toBeInvalid();
    expect(item).toHaveAccessibleDescription("trop long");
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Responsabilité 2 : trop long",
    );

    // Les positions ont changé : le message ne doit pas passer à un autre élément.
    click("Retirer : Responsabilité 1");
    expect(field("Responsabilité 1")).toBeValid();
  });

  it("conflit : garde la saisie et propose de recharger", async () => {
    vi.mocked(actions.updateAgentAction).mockResolvedValue(
      refusal("agent_version_conflict"),
    );
    form({ agent });
    type(/^Nom/, "Ma saisie");
    click("Enregistrer");

    const alert = await screen.findByRole("alert");
    await waitFor(() => expect(alert).toHaveFocus());
    expect(alert).toHaveTextContent(/rien n'a été enregistré/);
    expect(field(/^Nom/)).toHaveValue("Ma saisie");
    expect(screen.getByRole("link", { name: /^Recharger/ })).toHaveAttribute(
      "href",
      `/agents/${ID}/edit`,
    );
    expect(router.replace).not.toHaveBeenCalled();
  });

  it.each([
    [
      "délai dépassé",
      () => Promise.resolve({ status: "uncertain", reason: "délai dépassé" }),
    ],
    ["dashboard muet", () => Promise.reject(new Error("interne"))],
  ])("%s : ne dit pas que l'écriture a échoué", async (_, answer) => {
    vi.mocked(actions.createAgentAction).mockImplementation(
      answer as () => Promise<WriteResult<string>>,
    );
    form();
    type(/^Nom/, "Ma saisie");
    click("Créer l'agent");

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/a peut-être abouti/);
    expect(alert).not.toHaveTextContent(/interne|Rien n'a été/);
    expect(field(/^Nom/)).toHaveValue("Ma saisie");
    expect(screen.getByRole("link", { name: /^Vérifier/ })).toHaveAttribute(
      "href",
      "/agents",
    );
  });

  it("n'envoie qu'une fois, même après le succès", async () => {
    let finish: (result: WriteResult<string>) => void = () => {};
    vi.mocked(actions.createAgentAction).mockReturnValue(
      new Promise((resolve) => (finish = resolve)),
    );
    form();
    const element = screen.getByRole("form");
    fireEvent.submit(element);
    fireEvent.submit(element);
    finish(ok);
    await waitFor(() => expect(router.replace).toHaveBeenCalled());
    fireEvent.submit(element);

    expect(actions.createAgentAction).toHaveBeenCalledOnce();
    expect(
      screen.getByRole("button", { name: "Créer l'agent" }),
    ).toHaveAttribute("aria-busy", "true");
  });
});

describe("InstructionForm", () => {
  it("envoie le texte tel que le navigateur le rend", async () => {
    vi.mocked(actions.createInstructionsAction).mockResolvedValue({
      status: "ok",
      value: VERSION_ID,
    });
    render(<InstructionForm agentId={ID} initialContent={"a\r\nb"} />);
    expect(screen.getByText(/fins de ligne Windows/)).toBeInTheDocument();

    type(/^Instructions/, "\n  $1 <b>\t\nfin  \n");
    click("Créer la version");

    await waitFor(() =>
      expect(router.replace).toHaveBeenCalledWith(
        `/agents/${ID}/instructions/${VERSION_ID}`,
      ),
    );
    expect(actions.createInstructionsAction).toHaveBeenCalledWith(ID, {
      content: "\n  $1 <b>\t\nfin  \n",
      comment: null,
    });
  });

  it("n'envoie pas un texte que Next.js couperait", async () => {
    render(<InstructionForm agentId={ID} />);
    type(/^Instructions/, "é".repeat(500_001));
    click("Créer la version");

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /trop volumineuse/,
    );
    expect(actions.createInstructionsAction).not.toHaveBeenCalled();
  });
});

describe("VersionActions", () => {
  const setup = () =>
    render(
      <VersionActions
        agentId={ID}
        version={{ id: VERSION_ID, number: 2 }}
        active={false}
        replaces
      />,
    );

  it("n'active qu'après confirmation", async () => {
    vi.mocked(actions.activateInstructionsAction).mockResolvedValue(ok);
    setup();
    click("Activer cette version");
    const dialog = screen.getByRole("alertdialog", {
      name: "Activer la version 2 ?",
    });
    expect(dialog).toHaveAccessibleDescription(/remplacera la version active/);
    expect(actions.activateInstructionsAction).not.toHaveBeenCalled();

    click("Activer la version");
    await waitFor(() => expect(dialog).not.toBeInTheDocument());
    expect(actions.activateInstructionsAction).toHaveBeenCalledWith(
      ID,
      VERSION_ID,
    );
  });

  it("restaurer : dit que rien n'est activé, et garde le dialogue en cas d'échec", async () => {
    vi.mocked(actions.restoreInstructionsAction).mockResolvedValue(
      refusal("instruction_integrity_error"),
    );
    setup();
    click("Restaurer cette version");
    expect(screen.getByRole("alertdialog")).toHaveAccessibleDescription(
      /ne sera pas active/,
    );
    type("Commentaire", "Retour");
    click("Créer la nouvelle version");

    expect(await screen.findByRole("alert")).toHaveTextContent(/altérée/);
    expect(field("Commentaire")).toHaveValue("Retour");
    expect(actions.restoreInstructionsAction).toHaveBeenCalledWith(
      ID,
      VERSION_ID,
      "Retour",
    );
    expect(router.push).not.toHaveBeenCalled();
  });
});

it("InstructionDiff : nomme chaque bloc et n'interprète pas le texte", () => {
  const version = {
    id: ID,
    number: 1,
    author: "local",
    comment: null,
    createdAt: agent.createdAt,
  };
  const { container } = render(
    <InstructionDiff
      comparison={{
        from: version,
        to: version,
        identical: false,
        blocks: [
          { type: "removed", lines: ["a\r"] },
          { type: "added", lines: ["<img src=x>"] },
        ],
      }}
    />,
  );

  expect(container.querySelector("del")).toHaveTextContent("Retiré : - a␍");
  expect(container.querySelector("ins")).toHaveTextContent(
    "Ajouté : + <img src=x>",
  );
  expect(container.querySelector("img")).toBeNull();
});
