import Link from "next/link";

import { FilterForm } from "@/components/agents/filter-form";
import { NativeSelect } from "@/components/agents/native-select";
import { Button } from "@/components/ui/button";
import { buttonClassName } from "@/components/ui/button-style";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import {
  agentListHref,
  LEVEL_LABELS,
  STATE_LABELS,
  STATUS_TEXTS,
} from "@/lib/agents";
import {
  AGENT_LEVELS,
  AGENT_STATES,
  AGENT_STATUSES,
  type AgentListParams,
} from "@/lib/api";

/**
 * Formulaire GET : les filtres vont dans l'URL et l'API les applique. Liste et case natives, car
 * les primitives `Select` et `Checkbox` demandent du JavaScript. Le curseur n'est pas repris : de
 * nouveaux filtres repartent du début.
 */
export function AgentFilters({ params }: { params: AgentListParams }) {
  return (
    <FilterForm
      version={agentListHref(params)}
      action="/agents"
      role="search"
      aria-label="Filtrer les agents"
      className="grid gap-4 rounded-xl border bg-card p-4 text-card-foreground sm:grid-cols-2"
    >
      <Field label="Recherche" description="Dans le nom ou la fonction.">
        {(control) => (
          <Input
            {...control}
            type="search"
            name="search"
            defaultValue={params.search}
          />
        )}
      </Field>
      <Field label="Département" description="Code exact, en minuscules.">
        {(control) => (
          <Input
            {...control}
            name="department"
            defaultValue={params.department}
            autoCapitalize="none"
            spellCheck={false}
          />
        )}
      </Field>
      <Field label="État" description="Décidé par vous.">
        {(control) => (
          <NativeSelect
            {...control}
            name="state"
            defaultValue={params.state}
            emptyLabel="Tous les états"
            options={AGENT_STATES.map((value) => ({
              value,
              label: STATE_LABELS[value],
            }))}
          />
        )}
      </Field>
      <Field label="Statut" description="Activité en ce moment.">
        {(control) => (
          <NativeSelect
            {...control}
            name="status"
            defaultValue={params.status}
            emptyLabel="Tous les statuts"
            options={AGENT_STATUSES.map((value) => ({
              value,
              label: STATUS_TEXTS[value].label,
            }))}
          />
        )}
      </Field>
      <Field label="Niveau">
        {(control) => (
          <NativeSelect
            {...control}
            name="level"
            defaultValue={params.level}
            emptyLabel="Tous les niveaux"
            options={AGENT_LEVELS.map((value) => ({
              value,
              label: LEVEL_LABELS[value],
            }))}
          />
        )}
      </Field>
      <label className="flex min-h-6 w-fit cursor-pointer items-center gap-2 text-sm sm:col-span-2">
        <input
          type="checkbox"
          name="include_deleted"
          value="true"
          defaultChecked={
            params.include_deleted !== undefined &&
            params.include_deleted !== "false"
          }
          className="size-4 accent-primary focus-visible:outline-2 focus-visible:outline-offset-2"
        />
        Inclure les agents supprimés
      </label>
      <div className="flex flex-wrap gap-2 sm:col-span-2">
        <Button type="submit">Filtrer</Button>
        {Object.keys(params).length > 0 && (
          <Link
            href="/agents"
            className={buttonClassName({ variant: "ghost" })}
          >
            Effacer les filtres
          </Link>
        )}
      </div>
    </FilterForm>
  );
}
