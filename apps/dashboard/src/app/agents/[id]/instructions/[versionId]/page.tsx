import type { Metadata } from "next";

import { AgentSubPage } from "@/components/agents/agent-sub-page";
import { DateTime } from "@/components/agents/date-time";
import { VersionState } from "@/components/agents/instruction-list";
import { InstructionProblem } from "@/components/agents/instruction-problem";
import { TextLink } from "@/components/agents/text-link";
import { VersionActions } from "@/components/agents/version-actions";
import { getInstructionVersion } from "@/lib/api";

export const metadata: Metadata = {
  title: "Version d'instructions · AI Company OS",
};

export default async function InstructionVersionPage({
  params,
}: {
  params: Promise<{ id: string; versionId: string }>;
}) {
  const { id, versionId } = await params;
  const versions = `/agents/${id}/instructions`;
  const href = `${versions}/${versionId}`;

  return (
    <AgentSubPage id={id} title="Version d'instructions" href={href}>
      {async (agent) => {
        const result = await getInstructionVersion(id, versionId);
        if (result.status !== "ok") {
          return <InstructionProblem result={result} href={href} />;
        }
        const version = result.value;
        const activeId = agent.activeInstructionVersionId;
        const active = version.id === activeId;
        return (
          <>
            <TextLink href={versions}>Toutes les versions</TextLink>
            <div className="flex flex-col gap-2 text-sm">
              <div className="flex flex-wrap items-center gap-3">
                <h2 className="text-xl font-semibold">
                  Version {version.number}
                </h2>
                <VersionState active={active} />
              </div>
              <p className="text-muted-foreground">
                Créée le <DateTime value={version.createdAt} /> par{" "}
                {version.author}.
              </p>
              {version.comment && (
                <p className="wrap-anywhere whitespace-pre-line">
                  {version.comment}
                </p>
              )}
              {!active && <p>L&apos;agent n&apos;utilise pas cette version.</p>}
            </div>
            <VersionActions
              key={version.id}
              agentId={id}
              version={{ id: version.id, number: version.number }}
              active={active}
              replaces={activeId !== null}
            />
            <div className="flex flex-wrap gap-4">
              <TextLink href={`${versions}/new?from=${version.id}`}>
                Partir de cette version
              </TextLink>
              {activeId && !active && (
                <TextLink
                  href={`${versions}/compare?from=${activeId}&to=${version.id}`}
                >
                  Comparer à la version active
                </TextLink>
              )}
            </div>
            <pre
              role="region"
              aria-label="Contenu"
              // Focalisable pour défiler avec les flèches.
              tabIndex={0}
              className="max-h-[70vh] overflow-y-auto rounded-lg border bg-card p-4 font-mono text-sm wrap-anywhere whitespace-pre-wrap focus-visible:outline-2 focus-visible:outline-offset-2"
            >
              {version.content}
            </pre>
          </>
        );
      }}
    </AgentSubPage>
  );
}
