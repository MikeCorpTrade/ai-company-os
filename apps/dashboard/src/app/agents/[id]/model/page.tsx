import type { Metadata } from "next";

import { AgentModelSettings } from "@/components/agents/agent-model-settings";
import { AgentSubPage } from "@/components/agents/agent-sub-page";
import { getAgentModel, getModels } from "@/lib/api";

export const metadata: Metadata = {
  title: "Modèle · AI Company OS",
};

export default async function ModelPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const href = `/agents/${id}/model`;

  return (
    <AgentSubPage id={id} title="Modèle" href={href}>
      {async () => {
        const [current, models] = await Promise.all([
          getAgentModel(id),
          getModels(),
        ]);
        return (
          <AgentModelSettings agentId={id} current={current} models={models} />
        );
      }}
    </AgentSubPage>
  );
}
