import type { NextRequest } from "next/server";

/**
 * Refuse toute requête dont l'en-tête `Host` n'est pas local (TS-014).
 *
 * Sans login (avant E1), une page web hostile dont le nom DNS pointe vers 127.0.0.1 (DNS
 * rebinding) lirait sinon le dashboard, donc les données de l'API. Pas de `matcher` : le
 * contrôle vaut pour toutes les routes, fichiers statiques et Server Actions compris.
 *
 * `DASHBOARD_ALLOWED_HOSTS` : hôtes exacts, sans port, séparés par des virgules ; lue au runtime.
 */
const DEFAULT_ALLOWED_HOSTS = "localhost,127.0.0.1";
const HOST_HEADER =
  /^(\[[0-9a-f:.]+\]|[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?)(?::[0-9]{1,5})?$/;

export function proxy(request: NextRequest): Response | undefined {
  const allowed = (
    process.env.DASHBOARD_ALLOWED_HOSTS?.trim() || DEFAULT_ALLOWED_HOSTS
  )
    .split(",")
    .map((host) => host.trim().toLowerCase());
  const host = request.headers.get("host")?.toLowerCase() ?? "";
  const name = HOST_HEADER.exec(host)?.[1];
  if (name !== undefined && allowed.includes(name)) {
    return undefined;
  }
  return new Response("En-tête Host non autorisé", {
    status: 403,
    headers: { "Content-Type": "text/plain; charset=utf-8" },
  });
}
