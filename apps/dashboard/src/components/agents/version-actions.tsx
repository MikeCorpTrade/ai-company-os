"use client";

import { useRouter } from "next/navigation";
import { useRef, useState } from "react";

import {
  activateInstructionsAction,
  restoreInstructionsAction,
} from "@/app/agents/actions";
import { useReady, useWrite } from "@/components/agents/use-write";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { describeFailure, fieldError, FIELD_LABELS } from "@/lib/agents";
import type { WriteFailure } from "@/lib/api";

type VersionActionsProps = {
  agentId: string;
  version: { id: string; number: number };
  active: boolean;
  /** Une autre version est active et serait remplacée. */
  replaces: boolean;
};

function failureText(failure: WriteFailure | null): string | undefined {
  if (!failure) {
    return undefined;
  }
  const { title, text } = describeFailure(failure);
  return `${title}. ${text}`;
}

export function VersionActions({
  agentId,
  version,
  active,
  replaces,
}: VersionActionsProps) {
  const router = useRouter();
  const ready = useReady();
  const activation = useWrite();
  const restoration = useWrite();
  const [open, setOpen] = useState<"activate" | "restore" | null>(null);
  const [activated, setActivated] = useState(false);
  const [comment, setComment] = useState("");
  const confirmation = useRef<HTMLParagraphElement>(null);

  async function activate() {
    if (
      await activation.write(activateInstructionsAction, agentId, version.id)
    ) {
      activation.reset();
      setActivated(true);
      setOpen(null);
    }
  }

  async function restore() {
    const created = await restoration.write(
      restoreInstructionsAction,
      agentId,
      version.id,
      comment || null,
    );
    if (created) {
      setOpen(null);
      router.push(`/agents/${agentId}/instructions/${created.value}`);
    }
  }

  return (
    <>
      {activated && active && (
        <p
          ref={confirmation}
          tabIndex={-1}
          className="w-fit text-sm focus-visible:outline-2 focus-visible:outline-offset-2"
        >
          La version {version.number} est maintenant active.
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        {!active && (
          <Button disabled={!ready} onClick={() => setOpen("activate")}>
            Activer cette version
          </Button>
        )}
        <Button
          variant="outline"
          disabled={!ready}
          loading={restoration.pending}
          onClick={() => setOpen("restore")}
        >
          Restaurer cette version
        </Button>
      </div>
      <ConfirmDialog
        open={open === "activate"}
        onOpenChange={() => setOpen(null)}
        title={`Activer la version ${version.number} ?`}
        description={
          replaces
            ? "Elle remplacera la version active. L'ancienne reste disponible."
            : "Elle deviendra la version active de cet agent."
        }
        confirmLabel="Activer la version"
        loading={activation.pending}
        error={failureText(activation.failure)}
        // Une fois la version active, le bouton d'origine n'existe plus.
        finalFocus={() => confirmation.current}
        onConfirm={() => void activate()}
      />
      <ConfirmDialog
        open={open === "restore"}
        onOpenChange={() => setOpen(null)}
        title={`Restaurer la version ${version.number} ?`}
        description="Une nouvelle version sera créée avec le même contenu. Elle ne sera pas active : il faudra l'activer ensuite."
        confirmLabel="Créer la nouvelle version"
        loading={restoration.pending}
        error={failureText(restoration.failure)}
        onConfirm={() => void restore()}
      >
        <Field
          label={FIELD_LABELS.comment}
          description="Facultatif."
          error={fieldError(restoration.failure, "comment")}
        >
          {(control) => (
            <Input
              {...control}
              value={comment}
              autoComplete="off"
              onChange={(event) => setComment(event.target.value)}
            />
          )}
        </Field>
      </ConfirmDialog>
    </>
  );
}
