import Link from "next/link";

import { FilterForm } from "@/components/agents/filter-form";
import { Button } from "@/components/ui/button";
import { buttonClassName } from "@/components/ui/button-style";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { agentListHref, LEVEL_LABELS, STATUS_TEXTS } from "@/lib/agents";
import { AGENT_LEVELS, AGENT_STATUSES, type AgentListParams } from "@/lib/api";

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
      <Field label="Statut">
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

type NativeSelectProps = React.ComponentProps<"select"> & {
  emptyLabel: string;
  options: { value: string; label: string }[];
};

function NativeSelect({ emptyLabel, options, ...props }: NativeSelectProps) {
  return (
    <select
      // React n'applique pas un nouveau `defaultValue` à une liste déjà affichée.
      key={props.defaultValue?.toString()}
      className="h-9 w-full min-w-0 cursor-pointer rounded-md border border-input bg-card px-2 text-base focus-visible:outline-2 focus-visible:outline-offset-2 md:text-sm"
      {...props}
    >
      <option value="">{emptyLabel}</option>
      {options.map(({ value, label }) => (
        <option key={value} value={value}>
          {label}
        </option>
      ))}
    </select>
  );
}
