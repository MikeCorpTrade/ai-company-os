/** Libellés des agents et adresses de leurs pages. Les règles métier restent dans l'API. */
import type { AgentLevel, AgentListParams, AgentStatus } from "@/lib/api";

export const LEVEL_LABELS: Record<AgentLevel, string> = {
  executive: "Direction",
  lead: "Responsable",
  specialist: "Spécialiste",
};

type StatusText = {
  label: string;
  tone: "neutral" | "success" | "warning" | "info" | "destructive";
  /** Sens du statut, défini par l'ADR-0020. */
  description: string;
};

export const STATUS_TEXTS: Record<AgentStatus, StatusText> = {
  idle: {
    label: "Disponible",
    tone: "success",
    description: "Aucune exécution en cours.",
  },
  thinking: {
    label: "En réflexion",
    tone: "info",
    description: "Un appel au modèle est en cours.",
  },
  working: {
    label: "Au travail",
    tone: "info",
    description: "Un outil est en cours d'exécution.",
  },
  waiting: {
    label: "En attente",
    tone: "warning",
    description:
      "L'exécution attend une approbation, une réponse, un quota ou un nouvel essai.",
  },
  blocked: {
    label: "Bloqué",
    tone: "warning",
    description: "L'exécution attend une décision humaine.",
  },
  error: {
    label: "En erreur",
    tone: "destructive",
    description: "La dernière exécution a échoué.",
  },
  offline: {
    label: "Hors ligne",
    tone: "neutral",
    description: "Aucun signal récent du service qui exécute les agents.",
  },
};

/** Paramètres de l'URL transmis à l'API ; les autres sont ignorés. */
const LIST_PARAMS = [
  "search",
  "status",
  "department",
  "level",
  "include_deleted",
  "cursor",
] as const satisfies readonly (keyof AgentListParams)[];

/** Un champ vide du formulaire vaut « pas de filtre » ; un paramètre répété garde sa dernière valeur. */
export function readListParams(
  searchParams: Record<string, string | string[] | undefined>,
): AgentListParams {
  const params: AgentListParams = {};
  for (const name of LIST_PARAMS) {
    const value = [searchParams[name]].flat().at(-1);
    if (value?.trim()) {
      params[name] = value;
    }
  }
  return params;
}

export function agentListHref(params: AgentListParams): string {
  const query = new URLSearchParams(params).toString();
  return query ? `/agents?${query}` : "/agents";
}
