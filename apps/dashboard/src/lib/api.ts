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

export const DEFAULT_API_URL = "http://localhost:8000";

export class ApiConfigError extends Error {
  override name = "ApiConfigError";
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
};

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
    // DOMException (timeout) n'hérite pas toujours d'Error : on lit `name` directement.
    const name =
      typeof error === "object" && error !== null && "name" in error
        ? String(error.name)
        : "";
    return {
      status: "down",
      checkedAt,
      reason: REASONS[name] ?? "erreur inconnue",
    };
  }
}
