import * as React from "react";

import { cn } from "@/lib/utils";

type EmptyStateProps = Omit<React.ComponentProps<"div">, "title"> & {
  title: string;
  /** Niveau de titre, à choisir selon la place dans la page. */
  level: 2 | 3 | 4;
  description?: React.ReactNode;
  /** Action qui permet de sortir de l'état vide, si elle existe. */
  action?: React.ReactNode;
};

function EmptyState({
  title,
  level,
  description,
  action,
  className,
  ...props
}: EmptyStateProps) {
  const Heading = `h${level}` as const;
  return (
    <div
      data-slot="empty-state"
      className={cn(
        "flex flex-col items-center gap-4 rounded-xl border border-dashed px-6 py-12 text-center",
        className,
      )}
      {...props}
    >
      <div className="flex max-w-md flex-col gap-1">
        <Heading className="font-semibold">{title}</Heading>
        {description && (
          <p className="text-sm text-muted-foreground">{description}</p>
        )}
      </div>
      {action}
    </div>
  );
}

export { EmptyState };
