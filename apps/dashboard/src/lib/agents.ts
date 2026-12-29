/** Libellés des agents et adresses de leurs pages. Les règles métier restent dans l'API. */
import type {
  Agent,
  AgentLevel,
  AgentListParams,
  AgentStatus,
  WriteFailure,
} from "@/lib/api";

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

/** Champs modifiables d'un agent, sous leurs noms dans l'API. */
export type AgentFields = {
  name: string;
  job_title: string;
  department: string | null;
  /** Vide : non choisi, l'API le refuse. */
  level: AgentLevel | "";
  description: string;
  responsibilities: string[];
  objectives: string[];
  supervisor_id: string | null;
};

export type InstructionFields = { content: string; comment: string | null };

export const FIELD_LABELS: Record<
  keyof AgentFields | keyof InstructionFields,
  string
> = {
  name: "Nom",
  job_title: "Fonction",
  department: "Département",
  level: "Niveau",
  description: "Description",
  responsibilities: "Responsabilité",
  objectives: "Objectif",
  supervisor_id: "Superviseur",
  content: "Instructions",
  comment: "Commentaire",
};

/** « responsibilities.0 » devient « Responsabilité 1 ». */
function fieldLabel(field: string): string {
  const [name = "", index] = field.split(".");
  const label = Object.hasOwn(FIELD_LABELS, name)
    ? FIELD_LABELS[name as keyof typeof FIELD_LABELS]
    : name;
  return index === undefined ? label : `${label} ${Number(index) + 1}`;
}

/** Message de l'API pour un champ, à afficher sous celui-ci. */
export function fieldError(
  failure: WriteFailure | null,
  name: string,
): string | undefined {
  if (failure?.status !== "refused") {
    return undefined;
  }
  const messages = failure.fields.filter(({ field }) => field === name);
  return messages.map(({ message }) => message).join(" ; ") || undefined;
}

const REFUSALS: Record<string, { title: string; text: string }> = {
  validation_error: {
    title: "Certaines valeurs ne sont pas acceptées",
    text: "Rien n'a été enregistré.",
  },
  invalid_supervisor: {
    title: "Ce superviseur n'est pas accepté",
    text: "Rien n'a été enregistré.",
  },
  agent_name_taken: {
    title: "Ce nom est déjà pris",
    text: "Un autre agent porte déjà ce nom. Rien n'a été enregistré.",
  },
  agent_version_conflict: {
    title: "L'agent a été modifié entre-temps",
    text: "Pour ne pas écraser cette modification, rien n'a été enregistré. Votre saisie est toujours affichée : copiez ce que vous voulez garder avant de recharger.",
  },
  agent_not_found: {
    title: "Cet agent n'existe plus",
    text: "Il a pu être supprimé entre-temps. Rien n'a été enregistré.",
  },
  instruction_version_not_found: {
    title: "Cette version n'existe pas pour cet agent",
    text: "Rien n'a été enregistré.",
  },
  instruction_integrity_error: {
    title: "Cette version est altérée",
    text: "Son contenu ne correspond plus à son empreinte : elle ne peut être ni activée ni restaurée.",
  },
  payload_too_large: {
    title: "La saisie est trop volumineuse",
    text: "Raccourcissez-la. Rien n'a été enregistré.",
  },
};

/** Explication d'un échec ; `details` : un message par champ refusé. */
export function describeFailure(failure: WriteFailure): {
  title: string;
  text: string;
  details: string[];
} {
  if (failure.status === "uncertain") {
    return {
      title: "Enregistrement non confirmé",
      text: `Motif : ${failure.reason}. L'enregistrement a peut-être abouti : vérifiez avant de recommencer.`,
      details: [],
    };
  }
  const known = Object.hasOwn(REFUSALS, failure.code)
    ? REFUSALS[failure.code]
    : undefined;
  return {
    title: known?.title ?? "La demande a été refusée",
    text: known?.text ?? "Rien n'a été enregistré.",
    details: failure.fields.map(({ field, message }) =>
      field ? `${fieldLabel(field)} : ${message}` : message,
    ),
  };
}

/** Choix d'un superviseur, triés par nom ; la fonction aide à distinguer deux noms proches. */
export function toSupervisorChoices(
  agents: Agent[],
): { value: string; label: string }[] {
  return agents
    .map(({ id, name, jobTitle }) => ({
      value: id,
      label: `${name} (${jobTitle})`,
    }))
    .toSorted((a, b) => a.label.localeCompare(b.label, "fr"));
}
