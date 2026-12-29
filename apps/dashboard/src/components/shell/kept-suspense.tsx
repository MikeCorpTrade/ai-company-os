"use client";

import { Suspense, useState } from "react";

/**
 * `Suspense` facultatif, selon le choix fait au premier affichage. Une Server Action relit la page
 * avec d'autres en-têtes : suivre ce nouveau choix remonterait tout le contenu, et ferait perdre le
 * focus et les messages de confirmation.
 */
export function KeptSuspense({
  enabled,
  fallback,
  children,
}: {
  enabled: boolean;
  fallback: React.ReactNode;
  children: React.ReactNode;
}) {
  const [initiallyEnabled] = useState(enabled);
  return initiallyEnabled ? (
    <Suspense fallback={fallback}>{children}</Suspense>
  ) : (
    children
  );
}
