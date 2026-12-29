"use client";

import { ErrorMessage } from "@/components/shell/error-message";

/** Erreur dans une page : le shell reste affiché et utilisable. */
export default function PageError({
  error,
  retry,
}: {
  error: unknown;
  retry: () => void;
}) {
  return <ErrorMessage error={error} retry={retry} />;
}
