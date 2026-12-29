import type { Metadata } from "next";

import { AgentForm } from "@/components/agents/agent-form";
import { TextLink } from "@/components/agents/text-link";
import { toSupervisorChoices } from "@/lib/agents";
import { getAgentChoices } from "@/lib/api";

export const metadata: Metadata = {
  title: "Créer un agent · AI Company OS",
};

// Aucune donnée de la requête n'est lue : sans cela, la liste des superviseurs serait figée au build.
export const dynamic = "force-dynamic";

export default async function NewAgentPage() {
  const { agents, complete } = await getAgentChoices();

  return (
    <>
      <TextLink href="/agents">Tous les agents</TextLink>
      <h1 className="text-3xl font-semibold tracking-tight">Créer un agent</h1>
      <AgentForm
        supervisors={toSupervisorChoices(agents)}
        supervisorsComplete={complete}
      />
    </>
  );
}
