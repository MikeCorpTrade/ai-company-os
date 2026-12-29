"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { createAgentAction, updateAgentAction } from "@/app/agents/actions";
import { ItemsField, type Item } from "@/components/agents/items-field";
import { NativeSelect } from "@/components/agents/native-select";
import { useReady, useWrite } from "@/components/agents/use-write";
import { CheckLink, WriteError } from "@/components/agents/write-error";
import { Button } from "@/components/ui/button";
import { buttonClassName } from "@/components/ui/button-style";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import {
  fieldError,
  FIELD_LABELS,
  LEVEL_LABELS,
  type AgentFields,
} from "@/lib/agents";
import type { Agent } from "@/lib/api";

export type SupervisorChoice = { value: string; label: string };

type AgentFormProps = {
  /** Agent à modifier ; absent pour une création. */
  agent?: Agent;
  supervisors: SupervisorChoice[];
  /** Faux si la liste des superviseurs n'a pas pu être lue en entier. */
  supervisorsComplete: boolean;
};

const LEVELS = Object.entries(LEVEL_LABELS).map(([value, label]) => ({
  value,
  label,
}));

// Le navigateur retire les sauts de ligne d'un champ d'une ligne et les réduit à LF ailleurs. Les
// valeurs de départ suivent la même règle : un champ non touché n'est donc jamais renvoyé.
const oneLine = (text: string) => text.replace(/[\r\n]/g, "");
const multiLine = (text: string) => text.replace(/\r\n?/g, "\n");

function initialFields(agent?: Agent): AgentFields {
  return {
    name: oneLine(agent?.name ?? ""),
    job_title: oneLine(agent?.jobTitle ?? ""),
    department: agent?.department ?? null,
    level: agent?.level ?? "",
    description: multiLine(agent?.description ?? ""),
    responsibilities: (agent?.responsibilities ?? []).map(multiLine),
    objectives: (agent?.objectives ?? []).map(multiLine),
    supervisor_id: agent?.supervisorId ?? null,
  };
}

const toItems = (texts: string[]): Item[] =>
  texts.map((text, key) => ({ key, text }));
const toTexts = (items: Item[]) => items.map(({ text }) => text);

function changedFields(
  before: AgentFields,
  after: AgentFields,
): Partial<AgentFields> {
  return Object.fromEntries(
    Object.entries(after).filter(
      ([name, value]) =>
        JSON.stringify(value) !==
        JSON.stringify(before[name as keyof AgentFields]),
    ),
  );
}

/** Création ou modification du profil. Statut, version et dates restent posés par le backend. */
export function AgentForm({
  agent,
  supervisors,
  supervisorsComplete,
}: AgentFormProps) {
  const router = useRouter();
  const ready = useReady();
  const { write, pending, failure } = useWrite();
  // Figés à l'ouverture : la version envoyée doit rester celle dont part la saisie.
  const [initial] = useState(() => initialFields(agent));
  const [version] = useState(agent?.version);
  const [responsibilities, setResponsibilities] = useState(() =>
    toItems(initial.responsibilities),
  );
  const [objectives, setObjectives] = useState(() =>
    toItems(initial.objectives),
  );

  async function save(form: HTMLFormElement) {
    const read = (name: keyof AgentFields) =>
      (form.elements.namedItem(name) as HTMLInputElement).value;
    const fields: AgentFields = {
      name: read("name"),
      job_title: read("job_title"),
      department: read("department") || null,
      level: read("level") as AgentFields["level"],
      description: read("description"),
      responsibilities: toTexts(responsibilities),
      objectives: toTexts(objectives),
      supervisor_id: read("supervisor_id") || null,
    };
    let saved;
    if (agent && version !== undefined) {
      const changes = changedFields(initial, fields);
      saved = await write(updateAgentAction, agent.id, version, changes);
    } else {
      const { level, ...others } = fields;
      // Niveau non choisi : omis, l'API répond « champ obligatoire ».
      saved = await write(
        createAgentAction,
        level ? { ...others, level } : others,
      );
    }
    if (saved) {
      router.replace(`/agents/${saved.value}`);
    }
  }

  const profile = agent && `/agents/${agent.id}`;
  const conflict =
    failure?.status === "refused" && failure.code === "agent_version_conflict";

  return (
    <form
      // `post` : même sans JavaScript, la saisie n'irait jamais dans l'adresse.
      method="post"
      // Les règles viennent de l'API, pas du navigateur.
      noValidate
      // Sinon Firefox remet l'ancienne saisie après un rechargement, sur une version plus récente.
      autoComplete="off"
      aria-label={agent ? "Modifier l'agent" : "Créer un agent"}
      className="flex flex-col gap-6"
      onSubmit={(event) => {
        event.preventDefault();
        void save(event.currentTarget);
      }}
    >
      {failure && (
        <WriteError failure={failure}>
          {profile && conflict && (
            <>
              <CheckLink href={profile} newTab>
                Voir la fiche à jour
              </CheckLink>
              <CheckLink href={`${profile}/edit`}>
                Recharger et abandonner ma saisie
              </CheckLink>
            </>
          )}
          {failure.status === "uncertain" && (
            <CheckLink href={profile ?? "/agents"} newTab>
              {profile ? "Vérifier la fiche" : "Vérifier la liste des agents"}
            </CheckLink>
          )}
        </WriteError>
      )}
      <div className="grid gap-6 sm:grid-cols-2">
        <Field
          label={FIELD_LABELS.name}
          error={fieldError(failure, "name")}
          required
        >
          {(control) => (
            <Input {...control} name="name" defaultValue={initial.name} />
          )}
        </Field>
        <Field
          label={FIELD_LABELS.job_title}
          error={fieldError(failure, "job_title")}
          required
        >
          {(control) => (
            <Input
              {...control}
              name="job_title"
              defaultValue={initial.job_title}
            />
          )}
        </Field>
        <Field
          label={FIELD_LABELS.level}
          error={fieldError(failure, "level")}
          required
        >
          {(control) => (
            <NativeSelect
              {...control}
              name="level"
              defaultValue={initial.level}
              emptyLabel="Choisir…"
              options={LEVELS}
            />
          )}
        </Field>
        <Field
          label={FIELD_LABELS.department}
          description="Code en minuscules, chiffres et tirets, par exemple «&nbsp;strategie&nbsp;»."
          error={fieldError(failure, "department")}
        >
          {(control) => (
            <Input
              {...control}
              name="department"
              defaultValue={initial.department ?? ""}
              autoCapitalize="none"
              spellCheck={false}
            />
          )}
        </Field>
        <Field
          label={FIELD_LABELS.supervisor_id}
          description={
            supervisorsComplete
              ? undefined
              : "La liste est incomplète : tous les agents n'ont pas pu être lus."
          }
          error={fieldError(failure, "supervisor_id")}
          className="sm:col-span-2"
        >
          {(control) => (
            <NativeSelect
              {...control}
              name="supervisor_id"
              defaultValue={initial.supervisor_id ?? ""}
              emptyLabel="Aucun"
              options={supervisors}
            />
          )}
        </Field>
      </div>
      <Field
        label={FIELD_LABELS.description}
        description="Ne saisissez aucun secret : le profil est repris dans le journal d'audit."
        error={fieldError(failure, "description")}
        required
      >
        {(control) => (
          <Textarea
            {...control}
            name="description"
            defaultValue={initial.description}
          />
        )}
      </Field>
      <ItemsField
        name="responsibilities"
        legend="Responsabilités"
        addLabel="Ajouter une responsabilité"
        items={responsibilities}
        onChange={setResponsibilities}
        failure={failure}
      />
      <ItemsField
        name="objectives"
        legend="Objectifs"
        addLabel="Ajouter un objectif"
        items={objectives}
        onChange={setObjectives}
        failure={failure}
      />
      <noscript>
        <p className="text-sm">
          Activez JavaScript pour enregistrer ce formulaire.
        </p>
      </noscript>
      <div className="flex flex-wrap gap-2">
        <Button type="submit" loading={pending} disabled={!ready}>
          {agent ? "Enregistrer" : "Créer l'agent"}
        </Button>
        <Link
          href={profile ?? "/agents"}
          className={buttonClassName({ variant: "ghost" })}
        >
          Annuler
        </Link>
      </div>
    </form>
  );
}
