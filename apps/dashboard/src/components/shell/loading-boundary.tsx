import { headers } from "next/headers";
import { Suspense } from "react";

type LoadingBoundaryProps = {
  fallback: React.ReactNode;
  children: React.ReactNode;
};

/**
 * Affiche `fallback` pendant une navigation dans le dashboard, mais pas au premier chargement.
 *
 * Un `loading.tsx` s'appliquerait aux deux. Or, sur un document, il fige le statut HTTP à 200 (une
 * page introuvable ne répondrait plus 404) et il faut du JavaScript pour remplacer le squelette.
 * `Sec-Fetch-Dest` vaut `empty` pour les requêtes de navigation de Next.js ; absent, on attend.
 */
export async function LoadingBoundary({
  fallback,
  children,
}: LoadingBoundaryProps) {
  const destination = (await headers()).get("sec-fetch-dest");
  return destination === "empty" ? (
    <Suspense fallback={fallback}>{children}</Suspense>
  ) : (
    children
  );
}
