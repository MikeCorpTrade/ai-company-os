/**
 * Client API unique du dashboard.
 *
 * C'est le SEUL module autorisé à appeler `fetch` (règle ESLint `no-restricted-globals`) :
 * le dashboard ne parle qu'à l'API backend (CA2 de TS-003).
 *
 * Les appels partent du serveur Next.js (Server Components et Server Actions). L'URL est résolue au runtime :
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

export const AGENT_STATES = ["active", "disabled", "deleted"] as const;
/** État décidé par le CEO, indépendant du statut runtime. */
export type AgentState = (typeof AGENT_STATES)[number];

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
  activeInstructionVersionId: string | null;
  status: AgentStatus;
  version: number;
  createdAt: string;
  updatedAt: string;
  state: AgentState;
  disabledAt: string | null;
  disabledReason: string | null;
  deletedAt: string | null;
  deletedReason: string | null;
};

/** Filtres de `GET /agents`, transmis tels quels : c'est l'API qui les valide. */
export type AgentListParams = Partial<
  Record<
    | "search"
    | "state"
    | "status"
    | "department"
    | "level"
    | "include_deleted"
    | "cursor",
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

/** Version d'instructions sans son contenu. */
export type InstructionSummary = {
  id: string;
  number: number;
  author: string;
  comment: string | null;
  createdAt: string;
};
export type InstructionVersion = InstructionSummary & { content: string };

export type InstructionComparison = {
  from: InstructionSummary;
  to: InstructionSummary;
  identical: boolean;
  blocks: { type: DiffType; lines: string[] }[];
};
const DIFF_TYPES = ["equal", "added", "removed"] as const;
type DiffType = (typeof DIFF_TYPES)[number];

export type InstructionResult<T> =
  | { status: "ok"; value: T }
  | { status: "not-found" }
  /** Le hash du contenu ne correspond plus : l'API refuse de le rendre. */
  | { status: "altered" }
  | Unavailable;

const RISKS = ["low", "medium", "high"] as const;
export type Capability = {
  id: string;
  description: string;
  risk: (typeof RISKS)[number];
};

export type Permission = {
  id: string;
  capability: string;
  businessUnit: string;
  grantedBy: string;
  grantedAt: string;
  grantReason: string;
  revokedAt: string | null;
  revokeReason: string | null;
};

export const MODEL_STATES = [
  "available",
  "not_configured",
  "unknown_model",
  "paid_refused",
  "provider_disabled",
  "model_disabled",
] as const;
/** Utilisable maintenant, ou motif du refus : calculé par l'API à chaque lecture. */
export type ModelState = (typeof MODEL_STATES)[number];

export type CatalogModel = {
  id: string;
  provider: string;
  code: string;
  maxOutputTokens: number;
  state: ModelState;
};

export type ModelConfig = {
  modelId: string;
  provider: string;
  model: string;
  temperature: number | null;
  maxOutputTokens: number | null;
  author: string;
  createdAt: string;
};
export type AgentModel = { config: ModelConfig | null; state: ModelState };

export type ReadResult<T> =
  { status: "ok"; value: T } | { status: "not-found" } | Unavailable;

export type WriteFailure =
  /** Rien n'a été écrit. `field` et `message` viennent de l'API, sans valeur reçue. */
  | {
      status: "refused";
      code: string;
      fields: { field: string | null; message: string }[];
    }
  /** Pas de réponse exploitable : l'écriture a peut-être abouti. */
  | { status: "uncertain"; reason: string };
export type WriteResult<T> = { status: "ok"; value: T } | WriteFailure;

const DATA_TIMEOUT_MS = 5000;
const AGENTS_PER_PAGE = 20;
// Maximum de l'API par page ; au-delà de 1 000 agents, la liste de choix est annoncée incomplète.
const CHOICES_PER_PAGE = 100;
const MAX_CHOICE_PAGES = 10;
const UUID = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

function isUuid(value: unknown): value is string {
  return typeof value === "string" && UUID.test(value);
}

/** Une page de `GET /agents`. Ne lève jamais. */
export async function getAgents(
  params: AgentListParams,
  limit = AGENTS_PER_PAGE,
): Promise<AgentListResult> {
  const query = new URLSearchParams({
    ...params,
    limit: String(limit),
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

/** Agents non supprimés, pour une liste de choix ; `complete` : faux s'il en manque. */
export async function getAgentChoices(): Promise<{
  agents: Agent[];
  complete: boolean;
}> {
  const agents: Agent[] = [];
  let cursor: string | null = null;
  for (let page = 0; page < MAX_CHOICE_PAGES; page += 1) {
    const result: AgentListResult = await getAgents(
      cursor ? { cursor } : {},
      CHOICES_PER_PAGE,
    );
    if (result.status !== "ok") {
      return { agents, complete: false };
    }
    agents.push(...result.agents);
    cursor = result.nextCursor;
    if (cursor === null) {
      return { agents, complete: true };
    }
  }
  return { agents, complete: false };
}

/**
 * `GET /agents/{id}`, agent supprimé compris : `deletedAt` le signale. Ne lève jamais.
 * `cache` : le titre de l'onglet et la page partagent un seul appel par requête.
 */
export const getAgent = cache(async (id: string): Promise<AgentResult> => {
  // Contrôlé avant l'appel : l'identifiant vient de l'URL et devient un segment de chemin.
  if (!isUuid(id)) {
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

/** Versions sans contenu, la plus récente d'abord ; `cursor` : `nextCursor` de la page d'avant. */
export function getInstructionVersions(
  agentId: string,
  cursor?: string,
): Promise<
  InstructionResult<{
    versions: InstructionSummary[];
    nextCursor: number | null;
  }>
> {
  const query = cursor ? `?${new URLSearchParams({ cursor })}` : "";
  return getInstructions(agentId, query, (value) => {
    const page = readRecord(value);
    return {
      versions: readArray(page.items).map(readInstructionSummary),
      nextCursor: readNullable(page.next_cursor, readInteger),
    };
  });
}

export const getInstructionVersion = cache(
  async (
    agentId: string,
    versionId: string,
  ): Promise<InstructionResult<InstructionVersion>> =>
    isUuid(versionId)
      ? getInstructions(agentId, `/${versionId}`, readInstructionVersion)
      : { status: "not-found" },
);

export async function compareInstructions(
  agentId: string,
  from: string,
  to: string,
): Promise<InstructionResult<InstructionComparison>> {
  if (!isUuid(from) || !isUuid(to)) {
    return { status: "not-found" };
  }
  return getInstructions(
    agentId,
    `/compare?${new URLSearchParams({ from, to })}`,
    readInstructionComparison,
  );
}

async function getInstructions<T>(
  agentId: string,
  suffix: string,
  read: (value: unknown) => T,
): Promise<InstructionResult<T>> {
  if (!isUuid(agentId)) {
    return { status: "not-found" };
  }
  try {
    const response = await getData(`/agents/${agentId}/instructions${suffix}`);
    if (response.ok) {
      return { status: "ok", value: read(await response.json()) };
    }
    if (response.status === 404) {
      return { status: "not-found" };
    }
    const { code } = await readRefusal(response);
    return code === ALTERED ? { status: "altered" } : unavailable(response);
  } catch (error) {
    return { status: "unavailable", reason: failureReason(error) };
  }
}

/** Permissions, la plus récente d'abord ; `history` : révoquées comprises. */
export async function getPermissions(
  agentId: string,
  { history, cursor }: { history: boolean; cursor?: string },
): Promise<
  ReadResult<{ permissions: Permission[]; nextCursor: string | null }>
> {
  if (!isUuid(agentId)) {
    return { status: "not-found" };
  }
  const query = new URLSearchParams({
    history: String(history),
    // Repère illisible : la liste repart du début.
    ...(isUuid(cursor) && { cursor }),
  });
  return readData(`/agents/${agentId}/permissions?${query}`, (value) => {
    const page = readRecord(value);
    return {
      permissions: readArray(page.items).map(readPermission),
      nextCursor: readNullable(page.next_cursor, readUuid),
    };
  });
}

export function getCapabilities(): Promise<ReadResult<Capability[]>> {
  return readData("/capabilities", (value) =>
    readArray(value).map((item) => {
      const capability = readRecord(item);
      return {
        id: readText(capability.id),
        description: readText(capability.description),
        risk: readOneOf(capability.risk, RISKS),
      };
    }),
  );
}

/** Catalogue complet, modèles refusés compris. */
export function getModels(): Promise<ReadResult<CatalogModel[]>> {
  return readData("/models", (value) =>
    readArray(value).map((item) => {
      const model = readRecord(item);
      return {
        id: readUuid(model.id),
        provider: readText(model.provider),
        code: readText(model.code),
        maxOutputTokens: readInteger(model.max_output_tokens),
        state: readOneOf(model.state, MODEL_STATES),
      };
    }),
  );
}

export async function getAgentModel(
  agentId: string,
): Promise<ReadResult<AgentModel>> {
  return isUuid(agentId)
    ? readData(`/agents/${agentId}/model`, (value) => {
        const model = readRecord(value);
        return {
          config: readNullable(model.config, readModelConfig),
          state: readOneOf(model.state, MODEL_STATES),
        };
      })
    : { status: "not-found" };
}

async function readData<T>(
  path: string,
  read: (value: unknown) => T,
): Promise<ReadResult<T>> {
  try {
    const response = await getData(path);
    if (response.ok) {
      return { status: "ok", value: read(await response.json()) };
    }
    return response.status === 404
      ? { status: "not-found" }
      : unavailable(response);
  } catch (error) {
    return { status: "unavailable", reason: failureReason(error) };
  }
}

// Écritures : appelées par les Server Actions. Les identifiants y sont contrôlés, car ils deviennent
// des segments de chemin ; le reste du corps est validé par l'API.

const ALTERED = "instruction_integrity_error";
const AGENT_NOT_FOUND = refused("agent_not_found");
const VERSION_NOT_FOUND = refused("instruction_version_not_found");

export function refused(code: string): WriteFailure {
  return { status: "refused", code, fields: [] };
}

const readCreatedId = (value: unknown) => readUuid(readRecord(value).id);

/** `POST /agents` ; rend l'identifiant du nouvel agent. */
export function createAgent(
  fields: Record<string, unknown>,
): Promise<WriteResult<string>> {
  return sendData("POST", "/agents", fields, readCreatedId);
}

/** `PATCH /agents/{id}` : les champs absents restent inchangés. */
export async function updateAgent(
  id: unknown,
  expectedVersion: number,
  changes: Record<string, unknown>,
): Promise<WriteResult<string>> {
  if (!isUuid(id)) {
    return AGENT_NOT_FOUND;
  }
  const body = { ...changes, expected_version: expectedVersion };
  return sendData("PATCH", `/agents/${id}`, body, readCreatedId);
}

/** Crée une version non active ; rend son identifiant. */
export async function createInstructions(
  agentId: unknown,
  fields: Record<string, unknown>,
): Promise<WriteResult<string>> {
  if (!isUuid(agentId)) {
    return AGENT_NOT_FOUND;
  }
  const path = `/agents/${agentId}/instructions`;
  return sendData("POST", path, fields, readCreatedId);
}

/** Crée une version non active, au contenu identique ; rend son identifiant. */
export async function restoreInstructions(
  agentId: unknown,
  versionId: unknown,
  comment: string | null,
): Promise<WriteResult<string>> {
  if (!isUuid(agentId)) {
    return AGENT_NOT_FOUND;
  }
  if (!isUuid(versionId)) {
    return VERSION_NOT_FOUND;
  }
  const path = `/agents/${agentId}/instructions/${versionId}/restore`;
  return sendData("POST", path, { comment }, readCreatedId);
}

export async function activateInstructions(
  agentId: unknown,
  versionId: unknown,
): Promise<WriteResult<string>> {
  if (!isUuid(agentId)) {
    return AGENT_NOT_FOUND;
  }
  if (!isUuid(versionId)) {
    return VERSION_NOT_FOUND;
  }
  const path = `/agents/${agentId}/instructions/active`;
  return sendData("PUT", path, { version_id: versionId }, readCreatedId);
}

export const STATE_CHANGES = ["disable", "enable", "delete"] as const;
export type StateChange = (typeof STATE_CHANGES)[number];

/** Désactive, réactive ou supprime : la répéter ne change rien. */
export async function changeAgentState(
  id: unknown,
  change: StateChange,
  reason: string,
): Promise<WriteResult<string>> {
  if (!isUuid(id)) {
    return AGENT_NOT_FOUND;
  }
  // `confirm` : le CEO a confirmé dans le dialogue, seul appelant de cette suppression.
  const body = change === "delete" ? { reason, confirm: true } : { reason };
  return sendData("POST", `/agents/${id}/${change}`, body, readCreatedId);
}

export async function grantPermission(
  agentId: unknown,
  fields: Record<string, unknown>,
): Promise<WriteResult<string>> {
  if (!isUuid(agentId)) {
    return AGENT_NOT_FOUND;
  }
  const path = `/agents/${agentId}/permissions`;
  return sendData("POST", path, fields, readCreatedId);
}

export async function revokePermission(
  agentId: unknown,
  permissionId: unknown,
  reason: string,
): Promise<WriteResult<string>> {
  if (!isUuid(agentId)) {
    return AGENT_NOT_FOUND;
  }
  if (!isUuid(permissionId)) {
    return refused("permission_not_found");
  }
  const path = `/agents/${agentId}/permissions/${permissionId}/revoke`;
  return sendData("POST", path, { reason }, readCreatedId);
}

/** Rend l'identifiant de la configuration active. */
export async function chooseModel(
  agentId: unknown,
  fields: Record<string, unknown>,
): Promise<WriteResult<string>> {
  if (!isUuid(agentId)) {
    return AGENT_NOT_FOUND;
  }
  return sendData("PUT", `/agents/${agentId}/model`, fields, (value) =>
    readCreatedId(readRecord(value).config),
  );
}

/** Ne lève jamais et ne réessaie jamais : une écriture sans réponse a pu aboutir. */
async function sendData<T>(
  method: "POST" | "PATCH" | "PUT",
  path: string,
  body: Record<string, unknown>,
  read: (value: unknown) => T,
): Promise<WriteResult<T>> {
  try {
    const response = await fetch(`${getApiBaseUrl()}${path}`, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      cache: "no-store",
      signal: AbortSignal.timeout(DATA_TIMEOUT_MS),
    });
    if (response.ok) {
      return { status: "ok", value: read(await response.json()) };
    }
    const refusal = await readRefusal(response);
    return response.status < 500 || refusal.code === ALTERED
      ? { status: "refused", ...refusal }
      : { status: "uncertain", reason: unavailable(response).reason };
  } catch (error) {
    return { status: "uncertain", reason: failureReason(error) };
  }
}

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
  if (!isUuid(text)) {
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

function readNumber(value: unknown): number {
  if (typeof value !== "number") {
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
    activeInstructionVersionId: readNullable(
      agent.active_instruction_version_id,
      readUuid,
    ),
    status: readOneOf(agent.status, AGENT_STATUSES),
    version: readInteger(agent.version),
    createdAt: readDate(agent.created_at),
    updatedAt: readDate(agent.updated_at),
    state: readOneOf(agent.state, AGENT_STATES),
    disabledAt: readNullable(agent.disabled_at, readDate),
    disabledReason: readNullable(agent.disabled_reason, readText),
    deletedAt: readNullable(agent.deleted_at, readDate),
    deletedReason: readNullable(agent.deleted_reason, readText),
  };
}

function readPermission(value: unknown): Permission {
  const permission = readRecord(value);
  return {
    id: readUuid(permission.id),
    capability: readText(permission.capability),
    businessUnit: readText(permission.business_unit),
    grantedBy: readText(permission.granted_by),
    grantedAt: readDate(permission.granted_at),
    grantReason: readText(permission.grant_reason),
    revokedAt: readNullable(permission.revoked_at, readDate),
    revokeReason: readNullable(permission.revoke_reason, readText),
  };
}

function readModelConfig(value: unknown): ModelConfig {
  const config = readRecord(value);
  return {
    modelId: readUuid(config.model_id),
    provider: readText(config.provider),
    model: readText(config.model),
    temperature: readNullable(config.temperature, readNumber),
    maxOutputTokens: readNullable(config.max_output_tokens, readInteger),
    author: readText(config.author),
    createdAt: readDate(config.created_at),
  };
}

/** Noms des paramètres fautifs d'une réponse 422 ; les messages de l'API ne sont pas repris. */
function readFieldNames(value: unknown): string[] {
  return readArray(readRecord(value).fields)
    .map((error) => readRecord(error).field)
    .filter((field) => typeof field === "string");
}

/** Code et champs d'une réponse d'erreur ; illisible, elle garde son seul statut HTTP. */
async function readRefusal(
  response: Response,
): Promise<Omit<Extract<WriteFailure, { status: "refused" }>, "status">> {
  try {
    const error = readRecord(await response.json());
    return {
      code: readText(error.code),
      fields: readArray(error.fields).map((item) => {
        const { field, message } = readRecord(item);
        return {
          field: readNullable(field, readText),
          message: readText(message),
        };
      }),
    };
  } catch {
    return { code: `http_${response.status}`, fields: [] };
  }
}

function readInstructionSummary(value: unknown): InstructionSummary {
  const version = readRecord(value);
  return {
    id: readUuid(version.id),
    number: readInteger(version.number),
    author: readText(version.author),
    comment: readNullable(version.comment, readText),
    createdAt: readDate(version.created_at),
  };
}

function readInstructionVersion(value: unknown): InstructionVersion {
  return {
    ...readInstructionSummary(value),
    content: readText(readRecord(value).content),
  };
}

function readInstructionComparison(value: unknown): InstructionComparison {
  const comparison = readRecord(value);
  return {
    from: readInstructionSummary(comparison.from_version),
    to: readInstructionSummary(comparison.to_version),
    identical: comparison.identical === true,
    blocks: readArray(comparison.blocks).map((item) => {
      const block = readRecord(item);
      return {
        type: readOneOf(block.type, DIFF_TYPES),
        lines: readArray(block.lines).map(readText),
      };
    }),
  };
}
