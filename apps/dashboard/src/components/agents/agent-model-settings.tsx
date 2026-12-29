import { AgentsUnavailable } from "@/components/agents/agents-unavailable";
import { DateTime } from "@/components/agents/date-time";
import { ModelForm } from "@/components/agents/model-form";
import { Alert } from "@/components/ui/alert";
import { EmptyState } from "@/components/ui/empty-state";
import { MODEL_STATE_TEXTS } from "@/lib/agents";
import type { AgentModel, CatalogModel, ReadResult } from "@/lib/api";

type AgentModelSettingsProps = {
  agentId: string;
  current: ReadResult<AgentModel>;
  models: ReadResult<CatalogModel[]>;
};

export function AgentModelSettings({
  agentId,
  current,
  models,
}: AgentModelSettingsProps) {
  if (current.status !== "ok" || models.status !== "ok") {
    return (
      <AgentsUnavailable
        title="Le modèle de l'agent est indisponible"
        reason={
          [current, models].find((result) => result.status === "unavailable")
            ?.reason ?? "réponse inattendue de l'API"
        }
        href={`/agents/${agentId}/model`}
      />
    );
  }

  const { config, state } = current.value;
  const usable = models.value.filter((model) => model.state === "available");
  const refused = models.value.filter((model) => model.state !== "available");
  return (
    <>
      <section aria-labelledby="actuel" className="flex flex-col gap-4">
        <h2 id="actuel" className="text-xl font-semibold">
          Modèle actuel
        </h2>
        {config ? (
          <>
            {state !== "available" && (
              <Alert tone="warning" title="Ce modèle n'est pas utilisable">
                {MODEL_STATE_TEXTS[state]}. L&apos;agent ne peut pas travailler
                avec, et aucun autre modèle n&apos;est choisi à sa place.
              </Alert>
            )}
            <p className="text-sm wrap-anywhere">
              {config.provider} / {config.model}, choisi le{" "}
              <DateTime value={config.createdAt} /> par {config.author}.
            </p>
            <p className="text-sm text-muted-foreground">
              Température :{" "}
              {config.temperature?.toLocaleString("fr-FR") ??
                "celle du fournisseur"}
              . Longueur maximale de réponse :{" "}
              {config.maxOutputTokens === null
                ? "celle du fournisseur"
                : `${config.maxOutputTokens} tokens`}
              .
            </p>
          </>
        ) : (
          <p className="text-sm">Aucun modèle choisi.</p>
        )}
      </section>
      <section aria-labelledby="choisir" className="flex flex-col gap-4">
        <h2 id="choisir" className="text-xl font-semibold">
          Choisir un modèle
        </h2>
        {usable.length > 0 ? (
          <ModelForm agentId={agentId} models={usable} config={config} />
        ) : (
          <EmptyState
            level={3}
            title="Aucun modèle utilisable"
            description="Un modèle doit d'abord être ajouté au catalogue et activé."
          />
        )}
        {refused.length > 0 && (
          <div className="text-sm">
            <h3 className="font-medium">Modèles non utilisables</h3>
            <ul className="mt-1 list-disc pl-5 wrap-anywhere">
              {refused.map((model) => (
                <li key={model.id}>
                  {model.provider} / {model.code} :{" "}
                  {MODEL_STATE_TEXTS[model.state]}
                </li>
              ))}
            </ul>
          </div>
        )}
      </section>
    </>
  );
}
