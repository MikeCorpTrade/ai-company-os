import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  activateInstructions,
  compareInstructions,
  createAgent,
  createInstructions,
  getAgentChoices,
  getInstructionVersion,
  getInstructionVersions,
  restoreInstructions,
  updateAgent,
} from "./api";

const ID = "01890a5d-ac96-774b-bcce-b302099a8057";
const VERSION_ID = "01890a5d-ac96-774b-bcce-b302099a8058";
const VERSION = {
  id: VERSION_ID,
  agent_id: ID,
  number: 2,
  content: "\n texte \n",
  content_sha256: "0".repeat(64),
  author: "local",
  comment: null,
  created_at: "2026-01-02T03:04:05Z",
};

const fetchMock =
  vi.fn<(url: string, init?: RequestInit) => Promise<Response>>();
const reply = (body: unknown, status = 200) =>
  fetchMock.mockImplementation(async () => Response.json(body, { status }));
const lastCall = () => {
  const [url, init] = fetchMock.mock.lastCall!;
  return { url, method: init?.method, body: JSON.parse(String(init?.body)) };
};

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
  vi.stubEnv("API_INTERNAL_URL", "http://api:8000");
});
afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

const agentUrl = `http://api:8000/agents/${ID}`;

it.each([
  [
    () => createAgent({ name: "Nom" }),
    { method: "POST", url: "http://api:8000/agents", body: { name: "Nom" } },
  ],
  [
    // La version du champ dédié l'emporte sur celle qui serait glissée dans les champs.
    () => updateAgent(ID, 3, { name: "Nom", expected_version: 9 }),
    {
      method: "PATCH",
      url: agentUrl,
      body: { name: "Nom", expected_version: 3 },
    },
  ],
  [
    () => createInstructions(ID, { content: "a\r\nb ", comment: null }),
    {
      method: "POST",
      url: `${agentUrl}/instructions`,
      body: { content: "a\r\nb ", comment: null },
    },
  ],
  [
    () => restoreInstructions(ID, VERSION_ID, "Retour"),
    {
      method: "POST",
      url: `${agentUrl}/instructions/${VERSION_ID}/restore`,
      body: { comment: "Retour" },
    },
  ],
  [
    () => activateInstructions(ID, VERSION_ID),
    {
      method: "PUT",
      url: `${agentUrl}/instructions/active`,
      body: { version_id: VERSION_ID },
    },
  ],
])("envoie une seule requête JSON (cas %#)", async (send, expected) => {
  reply({ id: ID });

  expect(await send()).toEqual({ status: "ok", value: ID });
  expect(lastCall()).toEqual(expected);
  expect(fetchMock).toHaveBeenCalledOnce();
  expect(fetchMock.mock.lastCall?.[1]?.headers).toEqual({
    "Content-Type": "application/json",
  });
});

it.each(["..", `${ID}/instructions`, "", null, [ID], { id: ID }])(
  "identifiant %j : refusé sans appel réseau",
  async (id) => {
    for (const result of await Promise.all([
      updateAgent(id, 1, {}),
      createInstructions(id, {}),
      restoreInstructions(id, VERSION_ID, null),
      restoreInstructions(ID, id, null),
      activateInstructions(id, VERSION_ID),
      activateInstructions(ID, id),
    ])) {
      expect(result).toMatchObject({ status: "refused" });
    }
    expect(fetchMock).not.toHaveBeenCalled();
  },
);

describe("échec d'une écriture", () => {
  it("rend le code et les champs d'un refus", async () => {
    reply(
      {
        code: "agent_name_taken",
        message: "…",
        fields: [{ field: "name", message: "nom déjà utilisé" }],
        current_version: null,
      },
      409,
    );

    expect(await createAgent({})).toEqual({
      status: "refused",
      code: "agent_name_taken",
      fields: [{ field: "name", message: "nom déjà utilisé" }],
    });
  });

  it("refus illisible : garde le statut HTTP", async () => {
    fetchMock.mockResolvedValue(new Response("<html>", { status: 413 }));

    expect(await createAgent({})).toEqual({
      status: "refused",
      code: "http_413",
      fields: [],
    });
  });

  it("version altérée : refus certain malgré le statut 500", async () => {
    reply({ code: "instruction_integrity_error", fields: [] }, 500);

    expect(await activateInstructions(ID, VERSION_ID)).toMatchObject({
      status: "refused",
      code: "instruction_integrity_error",
    });
  });

  it.each([
    [500, "réponse en erreur (HTTP 500)"],
    [503, "base de données indisponible"],
  ])("HTTP %s : résultat incertain", async (status, reason) => {
    reply({ code: "x", message: "détail interne", fields: [] }, status);

    expect(await createAgent({})).toEqual({ status: "uncertain", reason });
  });

  it.each([
    [new DOMException("", "TimeoutError"), "délai dépassé"],
    [new TypeError("connect http://api:8000"), "réseau indisponible"],
  ])("%s : incertain, sans nouvel essai", async (error, reason) => {
    fetchMock.mockRejectedValue(error);

    expect(await createAgent({})).toEqual({ status: "uncertain", reason });
    expect(fetchMock).toHaveBeenCalledOnce();
  });

  it("succès au contenu inattendu : incertain", async () => {
    reply({}, 201);

    expect(await createAgent({})).toMatchObject({ status: "uncertain" });
  });
});

describe("lecture des instructions", () => {
  it("garde le contenu au caractère près", async () => {
    reply(VERSION);

    expect(await getInstructionVersion(ID, VERSION_ID)).toMatchObject({
      status: "ok",
      value: { number: 2, content: "\n texte \n" },
    });
  });

  it("lit une page de versions", async () => {
    reply({ items: [VERSION], next_cursor: 2 });

    expect(await getInstructionVersions(ID, "5")).toMatchObject({
      status: "ok",
      value: { versions: [{ id: VERSION_ID }], nextCursor: 2 },
    });
    expect(fetchMock.mock.lastCall?.[0]).toBe(
      `${agentUrl}/instructions?cursor=5`,
    );
  });

  it("lit une comparaison", async () => {
    const blocks = [{ type: "added", lines: ["a"] }];
    reply({
      from_version: VERSION,
      to_version: VERSION,
      identical: false,
      blocks,
    });

    expect(await compareInstructions(ID, VERSION_ID, ID)).toMatchObject({
      status: "ok",
      value: { identical: false, blocks },
    });
  });

  it.each([
    [404, "instruction_version_not_found", { status: "not-found" }],
    [500, "instruction_integrity_error", { status: "altered" }],
    [500, "internal_error", { status: "unavailable" }],
  ])("HTTP %s, %s", async (status, code, expected) => {
    reply({ code, message: "", fields: [] }, status);

    expect(await getInstructionVersions(ID)).toMatchObject(expected);
  });

  it("identifiant mal formé : introuvable, sans appel réseau", async () => {
    const results = await Promise.all([
      getInstructionVersions(".."),
      getInstructionVersion(ID, "active"),
      compareInstructions(ID, VERSION_ID, ""),
    ]);

    expect(results).toEqual(Array(3).fill({ status: "not-found" }));
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

describe("choix des superviseurs", () => {
  it("parcourt les pages jusqu'à la dernière", async () => {
    fetchMock
      .mockResolvedValueOnce(Response.json({ items: [], next_cursor: ID }))
      .mockResolvedValueOnce(Response.json({ items: [], next_cursor: null }));

    expect(await getAgentChoices()).toEqual({ agents: [], complete: true });
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
      "http://api:8000/agents?limit=100",
      `http://api:8000/agents?cursor=${ID}&limit=100`,
    ]);
  });

  it("s'arrête et le dit : liste trop longue ou API en échec", async () => {
    reply({ items: [], next_cursor: ID });
    expect(await getAgentChoices()).toMatchObject({ complete: false });
    expect(fetchMock).toHaveBeenCalledTimes(10);

    reply({}, 503);
    expect(await getAgentChoices()).toMatchObject({ complete: false });
  });
});
