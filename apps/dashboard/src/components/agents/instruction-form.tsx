"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";

import { createInstructionsAction } from "@/app/agents/actions";
import { useReady, useWrite } from "@/components/agents/use-write";
import { CheckLink, WriteError } from "@/components/agents/write-error";
import { Button } from "@/components/ui/button";
import { buttonClassName } from "@/components/ui/button-style";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { fieldError, FIELD_LABELS } from "@/lib/agents";

type InstructionFormProps = {
  agentId: string;
  /** Contenu de départ, repris d'une version existante. */
  initialContent?: string;
};

export function InstructionForm({
  agentId,
  initialContent = "",
}: InstructionFormProps) {
  const router = useRouter();
  const ready = useReady();
  const { write, pending, failure } = useWrite();
  const versions = `/agents/${agentId}/instructions`;

  async function save(form: HTMLFormElement) {
    const read = (name: string) =>
      (form.elements.namedItem(name) as HTMLInputElement).value;
    // `value` et non `FormData`, dont l'envoi changerait les sauts de ligne en CRLF.
    const created = await write(createInstructionsAction, agentId, {
      content: read("content"),
      comment: read("comment") || null,
    });
    if (created) {
      router.replace(`${versions}/${created.value}`);
    }
  }

  return (
    <form
      method="post"
      noValidate
      autoComplete="off"
      aria-label="Nouvelle version d'instructions"
      className="flex flex-col gap-6"
      onSubmit={(event) => {
        event.preventDefault();
        void save(event.currentTarget);
      }}
    >
      {failure && (
        <WriteError failure={failure}>
          {failure.status === "uncertain" && (
            <CheckLink href={versions} newTab>
              Vérifier la liste des versions
            </CheckLink>
          )}
        </WriteError>
      )}
      <Field
        label={FIELD_LABELS.content}
        description={
          <>
            Enregistrées telles quelles, espaces compris. Ne saisissez aucun
            secret.
            {initialContent.includes("\r") &&
              " Le texte de départ a des fins de ligne Windows (CRLF) : le navigateur les remplace par des fins de ligne simples (LF)."}
          </>
        }
        error={fieldError(failure, "content")}
        required
      >
        {(control) => (
          <Textarea
            {...control}
            name="content"
            defaultValue={initialContent}
            spellCheck={false}
            className="max-h-[60vh] min-h-64 font-mono"
          />
        )}
      </Field>
      <Field
        label={FIELD_LABELS.comment}
        description="Facultatif : ce qui change dans cette version."
        error={fieldError(failure, "comment")}
      >
        {(control) => <Input {...control} name="comment" />}
      </Field>
      <noscript>
        <p className="text-sm">
          Activez JavaScript pour enregistrer ce formulaire.
        </p>
      </noscript>
      <div className="flex flex-wrap gap-2">
        <Button type="submit" loading={pending} disabled={!ready}>
          Créer la version
        </Button>
        <Link href={versions} className={buttonClassName({ variant: "ghost" })}>
          Annuler
        </Link>
      </div>
    </form>
  );
}
