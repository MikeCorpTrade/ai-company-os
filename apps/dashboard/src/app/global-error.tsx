"use client";

import { ErrorMessage } from "@/components/shell/error-message";

import "./globals.css";

/**
 * Erreur dans le layout racine, que cette page remplace : ni shell ni cookie lu par le serveur.
 * Le thème suit donc le système.
 */
export default function GlobalError({
  error,
  retry,
}: {
  error: unknown;
  retry: () => void;
}) {
  return (
    <html lang="fr">
      <body className="antialiased">
        <title>Erreur · AI Company OS</title>
        <main className="mx-auto max-w-3xl p-4 sm:p-8">
          <ErrorMessage error={error} retry={retry} />
        </main>
      </body>
    </html>
  );
}
