"use client";

import { useEffect, useRef, useState } from "react";

import { grantPermissionAction } from "@/app/agents/actions";
import { Confirmation } from "@/components/agents/confirmation";
import { NativeSelect } from "@/components/agents/native-select";
import { useReady, useWrite } from "@/components/agents/use-write";
import { CheckLink, WriteError } from "@/components/agents/write-error";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { fieldError, FIELD_LABELS, RISK_LABELS } from "@/lib/agents";
import type { Capability } from "@/lib/api";

export function PermissionForm({
  agentId,
  capabilities,
}: {
  agentId: string;
  capabilities: Capability[];
}) {
  const ready = useReady();
  const { write, reset, pending, failure } = useWrite();
  // Un nombre et non un booléen : deux attributions de suite redonnent chacune le focus.
  const [granted, setGranted] = useState(0);
  const confirmation = useRef<HTMLParagraphElement>(null);

  useEffect(() => {
    confirmation.current?.focus();
  }, [granted]);

  async function save(form: HTMLFormElement) {
    const read = (name: string) =>
      (form.elements.namedItem(name) as HTMLInputElement | HTMLSelectElement)
        .value;
    const saved = await write(grantPermissionAction, agentId, {
      capability: read("capability"),
      business_unit: read("business_unit"),
      reason: read("reason"),
    });
    if (saved) {
      reset();
      form.reset();
      setGranted((count) => count + 1);
    }
  }

  return (
    <form
      method="post"
      noValidate
      autoComplete="off"
      aria-label="Accorder une permission"
      className="flex flex-col gap-4"
      onSubmit={(event) => {
        event.preventDefault();
        void save(event.currentTarget);
      }}
    >
      {failure && (
        <WriteError failure={failure}>
          {failure.status === "uncertain" && (
            <CheckLink href={`/agents/${agentId}/permissions`} newTab>
              Vérifier les permissions
            </CheckLink>
          )}
        </WriteError>
      )}
      {granted > 0 && !failure && (
        <Confirmation ref={confirmation}>Permission accordée.</Confirmation>
      )}
      <Field
        label={FIELD_LABELS.capability}
        error={fieldError(failure, "capability")}
        required
      >
        {(control) => (
          <NativeSelect
            {...control}
            name="capability"
            emptyLabel="Choisir une capacité"
            options={capabilities.map(({ id, description, risk }) => ({
              value: id,
              label: `${id} : ${description} (${RISK_LABELS[risk]})`,
            }))}
          />
        )}
      </Field>
      <Field
        label={FIELD_LABELS.business_unit}
        description="Code exact, en minuscules. Une permission vaut pour une seule Business Unit."
        error={fieldError(failure, "business_unit")}
        required
      >
        {(control) => (
          <Input
            {...control}
            name="business_unit"
            autoCapitalize="none"
            spellCheck={false}
          />
        )}
      </Field>
      <Field
        label={FIELD_LABELS.reason}
        description="Conservé dans l'historique. Ne saisissez aucun secret."
        error={fieldError(failure, "reason")}
        required
      >
        {(control) => <Input {...control} name="reason" />}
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
        Accorder la permission
      </Button>
    </form>
  );
}
