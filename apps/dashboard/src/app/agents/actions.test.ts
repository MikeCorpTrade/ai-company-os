// @vitest-environment node
import { revalidatePath } from "next/cache";
import { beforeEach, expect, it, vi } from "vitest";

import * as api from "@/lib/api";

import * as actions from "./actions";

vi.mock("next/cache", () => ({ revalidatePath: vi.fn() }));
vi.mock("@/lib/api", async (original) => ({
  ...(await original<typeof api>()),
  createAgent: vi.fn(),
  updateAgent: vi.fn(),
  createInstructions: vi.fn(),
  restoreInstructions: vi.fn(),
}));

const ID = "01890a5d-ac96-774b-bcce-b302099a8057";
const ok = { status: "ok", value: ID } as const;

beforeEach(() => {
  vi.mocked(revalidatePath).mockReset();
  vi.mocked(api.createAgent).mockReset().mockResolvedValue(ok);
  vi.mocked(api.updateAgent).mockReset().mockResolvedValue(ok);
  vi.mocked(api.createInstructions).mockReset().mockResolvedValue(ok);
  vi.mocked(api.restoreInstructions).mockReset().mockResolvedValue(ok);
});

it("transmet les champs attendus, puis rafraîchit les pages", async () => {
  const fields = { name: "Nom", department: null, objectives: ["Un"] };

  expect(await actions.createAgentAction(fields)).toEqual(ok);
  expect(api.createAgent).toHaveBeenCalledWith(fields);
  expect(revalidatePath).toHaveBeenCalledOnce();
});

it("ne rafraîchit rien après un refus", async () => {
  const refusal = api.refused("agent_version_conflict");
  vi.mocked(api.updateAgent).mockResolvedValue(refusal);

  expect(await actions.updateAgentAction(ID, 1, { name: "Nom" })).toEqual(
    refusal,
  );
  expect(revalidatePath).not.toHaveBeenCalled();
});

// Un appelant direct n'est pas tenu par les types.
const MALFORMED: { input: unknown }[] = [
  { input: null },
  { input: "texte" },
  { input: ["a"] },
  { input: { status: "idle" } },
  { input: { constructor: "a" } },
  { input: { name: 1 } },
  { input: { name: null } },
  { input: { objectives: "a" } },
  { input: { objectives: [{}] } },
];
it.each(MALFORMED)(
  "champs $input : refusés sans appeler l'API",
  async ({ input }) => {
    const refusal = { status: "refused", code: "invalid_request" };
    const fields = input as never;

    expect(await actions.createAgentAction(fields)).toMatchObject(refusal);
    expect(await actions.updateAgentAction(ID, 1, fields)).toMatchObject(
      refusal,
    );
    expect(await actions.createInstructionsAction(ID, fields)).toMatchObject(
      refusal,
    );
    expect(api.createAgent).not.toHaveBeenCalled();
    expect(api.updateAgent).not.toHaveBeenCalled();
    expect(api.createInstructions).not.toHaveBeenCalled();
  },
);

it("refuse une version ou un commentaire d'un autre type", async () => {
  await actions.updateAgentAction(ID, "1" as never, { name: "Nom" });
  await actions.restoreInstructionsAction(ID, ID, {} as never);

  expect(api.updateAgent).not.toHaveBeenCalled();
  expect(api.restoreInstructions).not.toHaveBeenCalled();
});
