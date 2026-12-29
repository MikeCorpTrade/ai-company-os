import type { Metadata } from "next";
import Link from "next/link";

import { AgentSubPage } from "@/components/agents/agent-sub-page";
import { InstructionList } from "@/components/agents/instruction-list";
import { InstructionProblem } from "@/components/agents/instruction-problem";
import { TextLink } from "@/components/agents/text-link";
import { buttonClassName } from "@/components/ui/button-style";
import { getInstructionVersions } from "@/lib/api";

export const metadata: Metadata = {
  title: "Instructions · AI Company OS",
};

export default async function InstructionsPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { id } = await params;
  const { cursor: rawCursor } = await searchParams;
  // Repère illisible : la liste repart du début.
  const cursor = /^\d{1,9}$/.exec([rawCursor].flat().at(-1) ?? "")?.[0];
  const href = `/agents/${id}/instructions`;

  return (
    <AgentSubPage id={id} title="Instructions" href={href}>
      {async (agent) => {
        const result = await getInstructionVersions(id, cursor);
        if (result.status !== "ok") {
          return <InstructionProblem result={result} href={href} />;
        }
        const { versions, nextCursor } = result.value;
        const activeId = agent.activeInstructionVersionId;
        return (
          <>
            <p className="text-sm text-muted-foreground">
              Une version ne change plus après sa création. L&apos;agent utilise
              la version active ; créer ou restaurer une version ne
              l&apos;active pas.
            </p>
            <div className="flex flex-wrap items-center gap-4">
              <Link href={`${href}/new`} className={buttonClassName()}>
                Nouvelle version
              </Link>
              {activeId ? (
                <TextLink href={`${href}/${activeId}`}>
                  Voir la version active
                </TextLink>
              ) : (
                <p className="text-sm">Aucune version active.</p>
              )}
            </div>
            <InstructionList
              href={href}
              versions={versions}
              activeId={activeId}
            />
            {(cursor || nextCursor) && (
              <nav
                aria-label="Pages de la liste"
                className="flex flex-wrap gap-2"
              >
                {cursor && (
                  <Link
                    href={href}
                    className={buttonClassName({ variant: "outline" })}
                  >
                    Revenir au début
                  </Link>
                )}
                {nextCursor && (
                  <Link
                    href={`${href}?cursor=${nextCursor}`}
                    prefetch={false}
                    className={buttonClassName({ variant: "outline" })}
                  >
                    Page suivante
                  </Link>
                )}
              </nav>
            )}
          </>
        );
      }}
    </AgentSubPage>
  );
}
