import * as React from "react";

import { cn } from "@/lib/utils";

const TONES = {
  neutral: "bg-muted-foreground",
  success: "bg-success",
  warning: "bg-warning",
  info: "bg-info",
  destructive: "bg-destructive",
} as const;

type StatusBadgeProps = Omit<React.ComponentProps<"span">, "children"> & {
  tone: keyof typeof TONES;
  /** Libellé obligatoire : la pastille colorée ne porte jamais seule l'information. */
  children: string;
};

function StatusBadge({
  tone,
  className,
  children,
  ...props
}: StatusBadgeProps) {
  return (
    <span
      data-slot="status-badge"
      className={cn(
        "inline-flex w-fit items-center gap-2 rounded-full border px-2.5 py-0.5 text-sm font-medium whitespace-nowrap",
        className,
      )}
      {...props}
    >
      <span
        aria-hidden="true"
        className={cn("size-2 shrink-0 rounded-full", TONES[tone])}
      />
      {children}
    </span>
  );
}

export { StatusBadge };
