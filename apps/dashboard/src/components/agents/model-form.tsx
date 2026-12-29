"use client";

import { useEffect, useRef, useState } from "react";

import { chooseModelAction } from "@/app/agents/actions";
import { Confirmation } from "@/components/agents/confirmation";
import { NativeSelect } from "@/components/agents/native-select";
import { useReady, useWrite } from "@/components/agents/use-write";
import { CheckLink, WriteError } from "@/components/agents/write-error";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { fieldError, FIELD_LABELS } from "@/lib/agents";
import type { CatalogModel, ModelConfig } from "@/lib/api";

type ModelFormProps = {
  agentId: string;
  /** Modèles utilisables. */
  models: CatalogModel[];
  config: ModelConfig | null;
};

/** Vide : valeur du fournisseur. Illisible : transmis tel quel, l'API le refuse. */
function readNumber(text: string): number | string | null {
  const value = text.trim().replace(",", ".");
  if (!value) {
    return null;
  }
  const number = Number(value);
  return Number.isFinite(number) ? number : text;
}

export function ModelForm({ agentId, models, config }: ModelFormProps) {
  const ready = useReady();
  const { write, reset, pending, failure } = useWrite();
  const [saved, setSaved] = useState(0);
  const confirmation = useRef<HTMLParagraphElement>(null);

  useEffect(() => {
    confirmation.current?.focus();
  }, [saved]);

  async function save(form: HTMLFormElement) {
    const read = (name: string) =>
      (form.elements.namedItem(name) as HTMLInputElement | HTMLSelectElement)
        .value;
    const modelId = read("model_id");
    const result = await write(chooseModelAction, agentId, {
      ...(modelId && { model_id: modelId }),
      temperature: readNumber(read("temperature")),
      max_output_tokens: readNumber(read("max_output_tokens")),
    });
    if (result) {
      reset();
      setSaved((count) => count + 1);
    }
  }

  return (
    <form
      method="post"
      noValidate
      autoComplete="off"
      aria-label="Choisir un modèle"
      className="flex flex-col gap-4"
      onSubmit={(event) => {
        event.preventDefault();
        void save(event.currentTarget);
      }}
    >
      {failure && (
        <WriteError failure={failure}>
          {failure.status === "uncertain" && (
            <CheckLink href={`/agents/${agentId}/model`} newTab>
              Vérifier le modèle actuel
            </CheckLink>
          )}
        </WriteError>
      )}
      {saved > 0 && !failure && (
        <Confirmation ref={confirmation}>Modèle enregistré.</Confirmation>
      )}
      <Field
        label={FIELD_LABELS.model_id}
        error={fieldError(failure, "model_id")}
        required
      >
        {(control) => (
          <NativeSelect
            {...control}
            name="model_id"
            // Un modèle devenu inutilisable n'est plus proposé.
            defaultValue={
              models.some(({ id }) => id === config?.modelId)
                ? config?.modelId
                : ""
            }
            emptyLabel="Choisir un modèle"
            options={models.map(({ id, provider, code, maxOutputTokens }) => ({
              value: id,
              label: `${provider} / ${code} (${maxOutputTokens} tokens au maximum)`,
            }))}
          />
        )}
      </Field>
      <Field
        label={FIELD_LABELS.temperature}
        description="Facultatif. Plus elle est haute, plus les réponses varient."
        error={fieldError(failure, "temperature")}
      >
        {(control) => (
          <Input
            {...control}
            name="temperature"
            inputMode="decimal"
            defaultValue={config?.temperature ?? ""}
          />
        )}
      </Field>
      <Field
        label={FIELD_LABELS.max_output_tokens}
        description="Facultatif, en tokens."
        error={fieldError(failure, "max_output_tokens")}
      >
        {(control) => (
          <Input
            {...control}
            name="max_output_tokens"
            inputMode="numeric"
            defaultValue={config?.maxOutputTokens ?? ""}
          />
        )}
      </Field>
      <noscript>
        <p className="text-sm">
          Activez JavaScript pour enregistrer ce formulaire.
        </p>
      </noscript>
      <Button
        type="submit"
        loading={pending}
        disabled={!ready}
        className="w-fit"
      >
        Enregistrer le modèle
      </Button>
    </form>
  );
}
