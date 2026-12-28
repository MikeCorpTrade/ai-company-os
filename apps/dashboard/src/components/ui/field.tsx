import * as React from "react";

import { cn } from "@/lib/utils";

/** Attributs à poser sur le contrôle : `Input`, `Textarea` ou `Select`. */
type FieldControlProps = {
  id: string;
  required?: true;
  "aria-describedby"?: string;
  "aria-invalid"?: true;
};

type FieldProps = {
  label: string;
  /** Aide permanente, annoncée avec le champ. */
  description?: React.ReactNode;
  /** Message d'erreur. Sa présence marque le champ comme invalide. */
  error?: string;
  required?: boolean;
  className?: string;
  children: (control: FieldControlProps) => React.ReactNode;
};

/**
 * Relie étiquette, aide, erreur et contrôle :
 * `<Field label="Nom" error={erreur}>{(control) => <Input {...control} name="nom" />}</Field>`
 */
function Field({
  label,
  description,
  error,
  required,
  className,
  children,
}: FieldProps) {
  const id = React.useId();
  const descriptionId = `${id}-description`;
  const errorId = `${id}-erreur`;
  const describedBy = [error && errorId, description && descriptionId]
    .filter(Boolean)
    .join(" ");

  return (
    <div data-slot="field" className={cn("flex flex-col gap-1.5", className)}>
      <label htmlFor={id} className="w-fit text-sm font-medium">
        {label}
        {required && (
          <>
            {" "}
            <span className="font-normal text-muted-foreground">
              (obligatoire)
            </span>
          </>
        )}
      </label>
      {children({
        id,
        ...(required && { required }),
        ...(describedBy && { "aria-describedby": describedBy }),
        ...(error && { "aria-invalid": true }),
      })}
      {error && (
        <p
          id={errorId}
          className="flex gap-1.5 text-sm wrap-anywhere text-destructive"
        >
          <svg
            aria-hidden="true"
            viewBox="0 0 16 16"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinecap="round"
            className="mt-0.5 size-4 shrink-0"
          >
            <circle cx="8" cy="8" r="6.25" />
            <path d="M8 5v3.5M8 11h.01" />
          </svg>
          {error}
        </p>
      )}
      {description && (
        <p id={descriptionId} className="text-sm text-muted-foreground">
          {description}
        </p>
      )}
    </div>
  );
}

export { Field, type FieldControlProps };
