import { notFound } from "next/navigation";

import { AgentsUnavailable } from "@/components/agents/agents-unavailable";
import { Alert } from "@/components/ui/alert";
import type { InstructionResult } from "@/lib/api";

/** Lecture d'instructions qui n'a rien rendu : introuvable, altérée ou indisponible. */
export function InstructionProblem({
  result,
  href,
}: {
  result: Exclude<InstructionResult<unknown>, { status: "ok" }>;
  href: string;
}) {
  if (result.status === "not-found") {
    notFound();
  }
  if (result.status === "altered") {
    return (
      <Alert tone="destructive" role="alert" title="Version altérée">
        Le contenu enregistré ne correspond plus à son empreinte. Il n&apos;est
        pas affiché, et cette version ne peut être ni activée ni restaurée.
      </Alert>
    );
  }
  return (
    <AgentsUnavailable
      title="Les instructions sont indisponibles"
      reason={result.reason}
      href={href}
    />
  );
}
