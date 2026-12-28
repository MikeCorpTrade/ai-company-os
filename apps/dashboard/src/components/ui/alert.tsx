import * as React from "react";

import { cn } from "@/lib/utils";

/** Chaque ton a sa couleur, sa forme et son nom : la couleur ne porte jamais seule le sens. */
const TONES = {
  info: {
    name: "Information",
    color: "text-info",
    icon: (
      <>
        <circle cx="8" cy="8" r="6.25" />
        <path d="M8 11V7.5M8 5h.01" />
      </>
    ),
  },
  success: {
    name: "Succès",
    color: "text-success",
    icon: (
      <>
        <circle cx="8" cy="8" r="6.25" />
        <path d="m5.5 8.25 1.75 1.75 3.25-3.75" />
      </>
    ),
  },
  warning: {
    name: "Attention",
    color: "text-warning",
    icon: (
      <>
        <path d="M8 2 1.75 13.25h12.5z" />
        <path d="M8 6.5v3M8 11.25h.01" />
      </>
    ),
  },
  destructive: {
    name: "Erreur",
    color: "text-destructive",
    icon: (
      <>
        <circle cx="8" cy="8" r="6.25" />
        <path d="m6 6 4 4m0-4-4 4" />
      </>
    ),
  },
} as const;

type AlertProps = Omit<React.ComponentProps<"div">, "title"> & {
  tone: keyof typeof TONES;
  title: string;
};

/**
 * Message lié à la page. Muet par défaut : pour un message qui apparaît après une action, ajouter
 * `role="alert"` (erreur) ou `role="status"` (autre).
 */
function Alert({ tone, title, className, children, ...props }: AlertProps) {
  const { name, color, icon } = TONES[tone];
  return (
    <div
      data-slot="alert"
      className={cn(
        "flex gap-3 rounded-lg border bg-card p-4 text-sm text-card-foreground",
        className,
      )}
      {...props}
    >
      <svg
        role="img"
        aria-label={name}
        viewBox="0 0 16 16"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
        className={cn("mt-0.5 size-4 shrink-0", color)}
      >
        {icon}
      </svg>
      <div className="flex min-w-0 flex-col gap-1 wrap-anywhere">
        <p className="font-medium">{title}</p>
        {children && <div className="text-muted-foreground">{children}</div>}
      </div>
    </div>
  );
}

export { Alert };
