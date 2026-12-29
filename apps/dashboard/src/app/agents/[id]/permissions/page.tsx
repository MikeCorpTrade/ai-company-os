import type { Metadata } from "next";
import Link from "next/link";

import { AgentSubPage } from "@/components/agents/agent-sub-page";
import { AgentsUnavailable } from "@/components/agents/agents-unavailable";
import { PermissionForm } from "@/components/agents/permission-form";
import { PermissionList } from "@/components/agents/permission-list";
import { TextLink } from "@/components/agents/text-link";
import { Alert } from "@/components/ui/alert";
import { buttonClassName } from "@/components/ui/button-style";
import { getCapabilities, getPermissions } from "@/lib/api";

export const metadata: Metadata = {
  title: "Permissions · AI Company OS",
};

export default async function PermissionsPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { id } = await params;
  const query = await searchParams;
  const history = [query.history].flat().at(-1) === "true";
  const cursor = [query.cursor].flat().at(-1);
  const href = `/agents/${id}/permissions`;
  const listHref = history ? `${href}?history=true` : href;

  return (
    <AgentSubPage id={id} title="Permissions" href={listHref}>
      {async (agent) => {
        const [permissions, capabilities] = await Promise.all([
          getPermissions(id, { history, cursor }),
          getCapabilities(),
        ]);
        const catalog = capabilities.status === "ok" ? capabilities.value : [];
        return (
          <>
            <p className="text-sm text-muted-foreground">
              Un agent ne peut faire que ce qui est accordé ici, une Business
              Unit à la fois. Tout le reste est refusé.
            </p>
            {agent.state === "disabled" && (
              <Alert tone="warning" title="Cet agent est désactivé">
                Ses permissions sont conservées, mais toute action est refusée.
              </Alert>
            )}
            <section
              aria-labelledby="accordees"
              className="flex flex-col gap-4"
            >
              <h2 id="accordees" className="text-xl font-semibold">
                {history ? "Historique" : "Permissions accordées"}
              </h2>
              <TextLink href={history ? href : `${href}?history=true`}>
                {history
                  ? "Masquer les permissions révoquées"
                  : "Voir aussi les permissions révoquées"}
              </TextLink>
              {permissions.status === "ok" && capabilities.status === "ok" ? (
                <PermissionList
                  agentId={id}
                  permissions={permissions.value.permissions}
                  descriptions={Object.fromEntries(
                    catalog.map((item) => [item.id, item.description]),
                  )}
                />
              ) : (
                <AgentsUnavailable
                  title="Les permissions sont indisponibles"
                  reason={
                    [permissions, capabilities].find(
                      (result) => result.status === "unavailable",
                    )?.reason ?? "réponse inattendue de l'API"
                  }
                  href={listHref}
                />
              )}
              {permissions.status === "ok" &&
                (cursor || permissions.value.nextCursor) && (
                  <nav
                    aria-label="Pages de la liste"
                    className="flex flex-wrap gap-2"
                  >
                    {cursor && (
                      <Link
                        href={listHref}
                        className={buttonClassName({ variant: "outline" })}
                      >
                        Revenir au début
                      </Link>
                    )}
                    {permissions.value.nextCursor && (
                      <Link
                        href={`${href}?${new URLSearchParams({
                          ...(history && { history: "true" }),
                          cursor: permissions.value.nextCursor,
                        })}`}
                        prefetch={false}
                        className={buttonClassName({ variant: "outline" })}
                      >
                        Page suivante
                      </Link>
                    )}
                  </nav>
                )}
            </section>
            {catalog.length > 0 && (
              <section
                aria-labelledby="accorder"
                className="flex flex-col gap-4"
              >
                <h2 id="accorder" className="text-xl font-semibold">
                  Accorder une permission
                </h2>
                <PermissionForm agentId={id} capabilities={catalog} />
              </section>
            )}
          </>
        );
      }}
    </AgentSubPage>
  );
}
