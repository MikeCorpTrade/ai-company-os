import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { getAgent, getAgents } from "./api";

const ID = "01890a5d-ac96-774b-bcce-b302099a8057";
const BODY = {
  id: ID,
  name: "Nom",
  job_title: "Fonction",
  department: null,
  level: "lead",
  description: "Texte",
  responsibilities: ["Une"],
  objectives: [],
  avatar: null,
  supervisor_id: null,
  active_instruction_version_id: null,
  model_config_id: null,
  status: "offline",
  version: 1,
  created_at: "2026-01-02T03:04:05Z",
  updated_at: "2026-01-02T03:04:05Z",
  state: "active",
  disabled_at: null,
  disabled_reason: null,
  deleted_at: null,
  deleted_reason: null,
};

const fetchMock = vi.fn<(url: string) => Promise<Response>>();
const reply = (body: unknown, status = 200) =>
  fetchMock.mockResolvedValue(Response.json(body, { status }));

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
  vi.stubEnv("API_INTERNAL_URL", "http://api:8000");
});
afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

it("lit une page d'agents et transmet les filtres encodés", async () => {
  reply({ items: [BODY], next_cursor: ID });

  const result = await getAgents({ search: "a&limit=9", level: "lead" });

  expect(result).toMatchObject({
    status: "ok",
    agents: [{ id: ID, jobTitle: "Fonction", deletedAt: null }],
    nextCursor: ID,
  });
  expect(fetchMock.mock.calls[0]?.[0]).toBe(
    "http://api:8000/agents?search=a%26limit%3D9&level=lead&limit=20",
  );
});

it("rend les noms des paramètres refusés, sans les messages de l'API", async () => {
  reply(
    {
      code: "validation_error",
      message: "détail",
      fields: [
        { field: "status", message: "détail" },
        { field: null, message: "détail" },
      ],
    },
    422,
  );

  expect(await getAgents({ status: "x" })).toEqual({
    status: "invalid",
    fields: ["status"],
  });
});

it.each([
  ["champ absent", { ...BODY, name: undefined }],
  ["statut inconnu", { ...BODY, status: "perdu" }],
  ["identifiant mal formé", { ...BODY, id: "../healthz" }],
  ["date illisible", { ...BODY, updated_at: "hier" }],
  ["liste mal typée", { ...BODY, objectives: [1] }],
])("refuse une réponse hors contrat : %s", async (_, item) => {
  const failure = {
    status: "unavailable",
    reason: "réponse inattendue de l'API",
  };
  reply({ items: [item], next_cursor: null });
  expect(await getAgents({})).toEqual(failure);
  reply(item);
  expect(await getAgent(ID)).toEqual(failure);
});

it("refuse une réponse qui n'est pas du JSON", async () => {
  fetchMock.mockResolvedValue(new Response("<html>"));

  expect(await getAgent(ID)).toMatchObject({
    reason: "réponse inattendue de l'API",
  });
});

it.each([
  [503, "base de données indisponible"],
  [500, "réponse en erreur (HTTP 500)"],
  [403, "réponse en erreur (HTTP 403)"],
])("HTTP %s : indisponible, avec un motif", async (status, reason) => {
  reply({ code: "x", message: "détail interne", fields: [] }, status);
  expect(await getAgents({})).toEqual({ status: "unavailable", reason });
  expect(await getAgent(ID)).toEqual({ status: "unavailable", reason });
});

it("ne lève pas si le réseau échoue, et tait l'adresse interne", async () => {
  fetchMock.mockRejectedValue(new TypeError("connect http://api:8000"));
  const failure = { status: "unavailable", reason: "réseau indisponible" };

  expect(await getAgents({})).toEqual(failure);
  expect(await getAgent(ID)).toEqual(failure);
});

it("lit un agent, supprimé compris", async () => {
  reply({ ...BODY, deleted_at: "2026-01-03T00:00:00Z" });

  expect(await getAgent(ID)).toMatchObject({
    status: "ok",
    agent: { deletedAt: "2026-01-03T00:00:00Z" },
  });
  expect(fetchMock.mock.calls[0]?.[0]).toBe(
    `http://api:8000/agents/${ID}?include_deleted=true`,
  );
});

it("agent inconnu : introuvable", async () => {
  reply({ code: "agent_not_found", message: "", fields: [] }, 404);

  expect(await getAgent(ID)).toEqual({ status: "not-found" });
});

it.each(["xyz", "..", "../healthz", `${ID}?a=b`, ""])(
  "identifiant mal formé (%j) : introuvable, sans appel réseau",
  async (id) => {
    expect(await getAgent(id)).toEqual({ status: "not-found" });
    expect(fetchMock).not.toHaveBeenCalled();
  },
);
