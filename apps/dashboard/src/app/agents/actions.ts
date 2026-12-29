"use server";
/**
 * Écritures sur les agents. Chaque fonction est un point d'entrée public (POST) : ses arguments ne
 * sont pas fiables, quel que soit leur type déclaré. La forme est contrôlée ici, les identifiants
 * dans `lib/api.ts`, les règles métier par l'API.
 */
import { revalidatePath } from "next/cache";

import {
  activateInstructions,
  createAgent,
  createInstructions,
  refused,
  restoreInstructions,
  updateAgent,
  type WriteResult,
} from "@/lib/api";
import type { AgentFields, InstructionFields } from "@/lib/agents";

type Check = (value: unknown) => boolean;

const isText: Check = (value) => typeof value === "string";
const isTextOrNull: Check = (value) => value === null || isText(value);
const isTextList: Check = (value) =>
  Array.isArray(value) && value.every(isText);

const AGENT_FIELDS: Record<keyof AgentFields, Check> = {
  name: isText,
  job_title: isText,
  department: isTextOrNull,
  level: isText,
  description: isText,
  responsibilities: isTextList,
  objectives: isTextList,
  supervisor_id: isTextOrNull,
};
const INSTRUCTION_FIELDS: Record<keyof InstructionFields, Check> = {
  content: isText,
  comment: isTextOrNull,
};

/** Copie des champs reçus ; `null` si l'un d'eux n'est pas attendu ou n'a pas le bon type. */
function readFields(
  value: unknown,
  checks: Record<string, Check>,
): Record<string, unknown> | null {
  if (typeof value !== "object" || value === null) {
    return null;
  }
  const entries = Object.entries(value);
  return entries.every(
    ([name, item]) => Object.hasOwn(checks, name) && checks[name]?.(item),
  )
    ? Object.fromEntries(entries)
    : null;
}

/** Après une écriture, les pages déjà visitées sont relues au lieu de revenir du cache. */
function refreshed<T>(result: WriteResult<T>): WriteResult<T> {
  if (result.status === "ok") {
    revalidatePath("/agents", "layout");
  }
  return result;
}

export async function createAgentAction(
  input: Partial<AgentFields>,
): Promise<WriteResult<string>> {
  const fields = readFields(input, AGENT_FIELDS);
  return fields
    ? refreshed(await createAgent(fields))
    : refused("invalid_request");
}

export async function updateAgentAction(
  id: string,
  expectedVersion: number,
  changes: Partial<AgentFields>,
): Promise<WriteResult<string>> {
  const fields = readFields(changes, AGENT_FIELDS);
  return fields && Number.isSafeInteger(expectedVersion)
    ? refreshed(await updateAgent(id, expectedVersion, fields))
    : refused("invalid_request");
}

export async function createInstructionsAction(
  agentId: string,
  input: InstructionFields,
): Promise<WriteResult<string>> {
  const fields = readFields(input, INSTRUCTION_FIELDS);
  return fields
    ? refreshed(await createInstructions(agentId, fields))
    : refused("invalid_request");
}

export async function restoreInstructionsAction(
  agentId: string,
  versionId: string,
  comment: string | null,
): Promise<WriteResult<string>> {
  return isTextOrNull(comment)
    ? refreshed(await restoreInstructions(agentId, versionId, comment))
    : refused("invalid_request");
}

export async function activateInstructionsAction(
  agentId: string,
  versionId: string,
): Promise<WriteResult<string>> {
  return refreshed(await activateInstructions(agentId, versionId));
}
