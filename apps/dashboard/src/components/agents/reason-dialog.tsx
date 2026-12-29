"use client";

import { useState } from "react";

import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { failureText, fieldError, FIELD_LABELS } from "@/lib/agents";
import type { WriteFailure } from "@/lib/api";

type ReasonDialogProps = Pick<
  React.ComponentProps<typeof ConfirmDialog>,
  | "open"
  | "title"
  | "description"
  | "confirmLabel"
  | "destructive"
  | "loading"
  | "finalFocus"
> & {
  failure: WriteFailure | null;
  onClose: () => void;
  onConfirm: (reason: string) => void;
};

/** Confirmation avec motif obligatoire, contrôlé par l'API et gardé dans l'audit. */
export function ReasonDialog({
  failure,
  onClose,
  onConfirm,
  ...dialog
}: ReasonDialogProps) {
  const [reason, setReason] = useState("");

  return (
    <ConfirmDialog
      {...dialog}
      error={failureText(failure)}
      onOpenChange={onClose}
      onConfirm={() => onConfirm(reason)}
    >
      <Field
        label={FIELD_LABELS.reason}
        description="Conservé dans l'historique. Ne saisissez aucun secret."
        error={fieldError(failure, "reason")}
        required
      >
        {(control) => (
          <Input
            {...control}
            value={reason}
            autoComplete="off"
            onChange={(event) => setReason(event.target.value)}
          />
        )}
      </Field>
    </ConfirmDialog>
  );
}
