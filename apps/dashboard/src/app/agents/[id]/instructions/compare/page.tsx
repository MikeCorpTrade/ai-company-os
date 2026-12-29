import type { Metadata } from "next";

import { AgentSubPage } from "@/components/agents/agent-sub-page";
import { InstructionDiff } from "@/components/agents/instruction-diff";
import { InstructionProblem } from "@/components/agents/instruction-problem";
import { TextLink } from "@/components/agents/text-link";
import { compareInstructions } from "@/lib/api";

export const metadata: Metadata = {
  title: "Comparer deux versions · AI Company OS",
};

export default async function CompareInstructionsPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { id } = await params;
  const query = await searchParams;
  const from = [query.from].flat().at(-1) ?? "";
  const to = [query.to].flat().at(-1) ?? "";
  const versions = `/agents/${id}/instructions`;
  const href = `${versions}/compare?${new URLSearchParams({ from, to })}`;

  return (
    <AgentSubPage id={id} title="Comparer deux versions" href={href}>
      {async () => {
        const result = await compareInstructions(id, from, to);
        if (result.status !== "ok") {
          return <InstructionProblem result={result} href={href} />;
        }
        const comparison = result.value;
        return (
          <>
            <p className="flex flex-wrap items-baseline gap-2 text-sm">
              De
              <TextLink href={`${versions}/${comparison.from.id}`}>
                {`la version ${comparison.from.number}`}
              </TextLink>
              à
              <TextLink href={`${versions}/${comparison.to.id}`}>
                {`la version ${comparison.to.number}`}
              </TextLink>
            </p>
            <InstructionDiff comparison={comparison} />
          </>
        );
      }}
    </AgentSubPage>
  );
}
