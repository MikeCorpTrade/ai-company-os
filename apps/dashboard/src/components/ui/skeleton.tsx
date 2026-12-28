import * as React from "react";

import { cn } from "@/lib/utils";

/** Forme grise à la place d'un contenu attendu. Muette : l'annonce vient de `SkeletonGroup`. */
function Skeleton({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="skeleton"
      aria-hidden="true"
      className={cn("h-4 animate-pulse rounded-md bg-muted", className)}
      {...props}
    />
  );
}

type SkeletonGroupProps = React.ComponentProps<"div"> & {
  /** Texte lu par les lecteurs d'écran. */
  label?: string;
};

function SkeletonGroup({
  label = "Chargement…",
  children,
  ...props
}: SkeletonGroupProps) {
  return (
    <div data-slot="skeleton-group" role="status" {...props}>
      <span className="sr-only">{label}</span>
      {children}
    </div>
  );
}

export { Skeleton, SkeletonGroup };
