/**
 * Client API unique du dashboard.
 *
 * C'est le SEUL module autorisé à appeler `fetch` (règle ESLint `no-restricted-globals`) :
 * le dashboard ne parle qu'à l'API backend (CA2 de TS-003). L'URL vient de
 * `NEXT_PUBLIC_API_URL` ; le défaut `http://localhost:8000` ne sert qu'au développement local.
 */

export const DEFAULT_API_URL = "http://localhost:8000";

export function getApiBaseUrl(): string {
  const raw = process.env.NEXT_PUBLIC_API_URL?.trim();
  return (raw && raw.length > 0 ? raw : DEFAULT_API_URL).replace(/\/+$/, "");
}

export type ApiHealth =
  | { status: "up"; checkedAt: string }
  | { status: "down"; checkedAt: string; reason: string };

const HEALTH_TIMEOUT_MS = 3000;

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
    const reason = error instanceof Error ? error.name : "Erreur inconnue";
    return { status: "down", checkedAt, reason };
  }
}
