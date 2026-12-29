/**
 * Client API unique du dashboard.
 *
 * C'est le SEUL module autorisé à appeler `fetch` (règle ESLint `no-restricted-globals`) :
 * le dashboard ne parle qu'à l'API backend (CA2 de TS-003).
 *
 * Les appels partent du serveur Next.js (Server Components). L'URL est résolue au runtime :
 * 1. `API_INTERNAL_URL` : URL vue par le serveur (ex. `http://api:8000` dans Compose) ;
 * 2. sinon `NEXT_PUBLIC_API_URL` (figée au build, vue par le navigateur) ;
 * 3. sinon, hors production uniquement, `http://localhost:8000`.
 */

import { cache } from "react";

export const DEFAULT_API_URL = "http://localhost:8000";

export class ApiConfigError extends Error {
  override name = "ApiConfigError";
}

/** Réponse 200 dont le contenu ne suit pas le contrat attendu. */
class ApiFormatError extends Error {
  override name = "ApiFormatError";
}

export function getApiBaseUrl(): string {
  const raw =
    process.env.API_INTERNAL_URL?.trim() ||
    process.env.NEXT_PUBLIC_API_URL?.trim() ||
    (process.env.NODE_ENV === "production" ? "" : DEFAULT_API_URL);
  if (!raw) {
    throw new ApiConfigError("URL de l'API absente en production");
  }
  let url: URL;
  try {
    url = new URL(raw);
  } catch {
    throw new ApiConfigError("URL de l'API invalide");
  }
  if (url.protocol !== "http:" && url.protocol !== "https:") {
    throw new ApiConfigError("Schéma d'URL de l'API non autorisé");
  }
  return url.toString().replace(/\/+$/, "");
}

export type ApiHealth =
  | { status: "up"; checkedAt: string }
  | { status: "down"; checkedAt: string; reason: string };

const HEALTH_TIMEOUT_MS = 3000;

const REASONS: Record<string, string> = {
  TimeoutError: "délai dépassé",
  TypeError: "réseau indisponible",
  ApiConfigError: "configuration de l'API invalide",
  ApiFormatError: "réponse inattendue de l'API",
  SyntaxError: "réponse inattendue de l'API",
};

/** Motif affichable d'un échec, sans le message d'origine : il peut contenir une URL interne. */
function failureReason(error: unknown): string {
  // DOMException (timeout) n'hérite pas toujours d'Error : on lit `name` directement.
  const name =
    typeof error === "object" && error !== null && "name" in error
      ? String(error.name)
      : "";
  return REASONS[name] ?? "erreur inconnue";
}

/** Interroge `GET /healthz` (liveness du backend). Ne lève jamais : renvoie un état. */
export async function getApiHealth(): Promise<ApiHealth> {
  const checkedAt = new Date().toISOString();
  try {
    const response = await fetch(`${getApiBaseUrl()}/healthz`, {
      cache: "no-store",
      signal: AbortSignal.timeout(HEALTH_TIMEOUT_MS),
    });
    if (response.ok) {
      return { status: "up", checkedAt };
    }
    return { status: "down", checkedAt, reason: `HTTP ${response.status}` };
  } catch (error) {
    return { status: "down", checkedAt, reason: failureReason(error) };
  }
}

export const AGENT_STATUSES = [
  "idle",
  "thinking",
  "working",
  "waiting",
  "blocked",
  "error",
  "offline",
] as const;
export type AgentStatus = (typeof AGENT_STATUSES)[number];

export const AGENT_LEVELS = ["executive", "lead", "specialist"] as const;
export type AgentLevel = (typeof AGENT_LEVELS)[number];

/** Champs de `AgentRead` utilisés par le dashboard. */
export type Agent = {
  id: string;
  name: string;
  jobTitle: string;
  department: string | null;
  level: AgentLevel;
  description: string;
  responsibilities: string[];
  objectives: string[];
  supervisorId: string | null;
  status: AgentStatus;
  version: number;
  createdAt: string;
  updatedAt: string;
  deletedAt: string | null;
};

/** Filtres de `GET /agents`, transmis tels quels : c'est l'API qui les valide. */
export type AgentListParams = Partial<
  Record<
    "search" | "status" | "department" | "level" | "include_deleted" | "cursor",
    string
  >
>;

type Unavailable = { status: "unavailable"; reason: string };

export type AgentListResult =
  | { status: "ok"; agents: Agent[]; nextCursor: string | null }
  /** Paramètres refusés par l'API ; `fields` : leurs noms, s'ils sont connus. */
  | { status: "invalid"; fields: string[] }
  | Unavailable;

export type AgentResult =
  { status: "ok"; agent: Agent } | { status: "not-found" } | Unavailable;

const DATA_TIMEOUT_MS = 5000;
const AGENTS_PER_PAGE = 20;
const UUID = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

/** Une page de `GET /agents`. Ne lève jamais. */
export async function getAgents(
  params: AgentListParams,
): Promise<AgentListResult> {
  const query = new URLSearchParams({
    ...params,
    limit: String(AGENTS_PER_PAGE),
  });
  try {
    const response = await getData(`/agents?${query}`);
    if (response.status === 422) {
      return {
        status: "invalid",
        fields: readFieldNames(await response.json()),
      };
    }
    if (!response.ok) {
      return unavailable(response);
    }
    const page = readRecord(await response.json());
    return {
      status: "ok",
      agents: readArray(page.items).map(readAgent),
      nextCursor: readNullable(page.next_cursor, readUuid),
    };
  } catch (error) {
    return { status: "unavailable", reason: failureReason(error) };
  }
}

/**
 * `GET /agents/{id}`, agent supprimé compris : `deletedAt` le signale. Ne lève jamais.
 * `cache` : le titre de l'onglet et la page partagent un seul appel par requête.
 */
export const getAgent = cache(async (id: string): Promise<AgentResult> => {
  // Contrôlé avant l'appel : l'identifiant vient de l'URL et devient un segment de chemin.
  if (!UUID.test(id)) {
    return { status: "not-found" };
  }
  try {
    const response = await getData(`/agents/${id}?include_deleted=true`);
    if (response.status === 404) {
      return { status: "not-found" };
    }
    if (!response.ok) {
      return unavailable(response);
    }
    return { status: "ok", agent: readAgent(await response.json()) };
  } catch (error) {
    return { status: "unavailable", reason: failureReason(error) };
  }
});

function getData(path: string): Promise<Response> {
  return fetch(`${getApiBaseUrl()}${path}`, {
    cache: "no-store",
    signal: AbortSignal.timeout(DATA_TIMEOUT_MS),
  });
}

function unavailable({ status }: Response): Unavailable {
  return {
    status: "unavailable",
    reason:
      status === 503
        ? "base de données indisponible"
        : `réponse en erreur (HTTP ${status})`,
  };
}

// Lecture du JSON reçu : chaque fonction rend une valeur du type attendu ou lève ApiFormatError.

function readRecord(value: unknown): Record<string, unknown> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new ApiFormatError();
  }
  return value as Record<string, unknown>;
}

function readArray(value: unknown): unknown[] {
  if (!Array.isArray(value)) {
    throw new ApiFormatError();
  }
  return value;
}

function readText(value: unknown): string {
  if (typeof value !== "string") {
    throw new ApiFormatError();
  }
  return value;
}

function readUuid(value: unknown): string {
  const text = readText(value);
  if (!UUID.test(text)) {
    throw new ApiFormatError();
  }
  return text;
}

function readDate(value: unknown): string {
  const text = readText(value);
  if (Number.isNaN(Date.parse(text))) {
    throw new ApiFormatError();
  }
  return text;
}

function readInteger(value: unknown): number {
  if (typeof value !== "number" || !Number.isInteger(value)) {
    throw new ApiFormatError();
  }
  return value;
}

function readOneOf<T extends string>(value: unknown, allowed: readonly T[]): T {
  const found = allowed.find((item) => item === value);
  if (found === undefined) {
    throw new ApiFormatError();
  }
  return found;
}

function readNullable<T>(
  value: unknown,
  read: (value: unknown) => T,
): T | null {
  return value === null ? null : read(value);
}

function readAgent(value: unknown): Agent {
  const agent = readRecord(value);
  return {
    id: readUuid(agent.id),
    name: readText(agent.name),
    jobTitle: readText(agent.job_title),
    department: readNullable(agent.department, readText),
    level: readOneOf(agent.level, AGENT_LEVELS),
    description: readText(agent.description),
    responsibilities: readArray(agent.responsibilities).map(readText),
    objectives: readArray(agent.objectives).map(readText),
    supervisorId: readNullable(agent.supervisor_id, readUuid),
    status: readOneOf(agent.status, AGENT_STATUSES),
    version: readInteger(agent.version),
    createdAt: readDate(agent.created_at),
    updatedAt: readDate(agent.updated_at),
    deletedAt: readNullable(agent.deleted_at, readDate),
  };
}

/** Noms des paramètres fautifs d'une réponse 422 ; les messages de l'API ne sont pas repris. */
function readFieldNames(value: unknown): string[] {
  return readArray(readRecord(value).fields)
    .map((error) => readRecord(error).field)
    .filter((field) => typeof field === "string");
}
