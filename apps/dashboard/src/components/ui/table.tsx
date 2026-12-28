import * as React from "react";

import { cn } from "@/lib/utils";

type TableProps = Omit<React.ComponentProps<"table">, "aria-labelledby"> & {
  /** Nom du tableau pour les lecteurs d'écran. */
  caption: string;
};

/** Tableau de données. Sur petit écran, il défile dans son cadre, au doigt ou au clavier. */
function Table({ caption, className, children, ...props }: TableProps) {
  const captionId = React.useId();
  return (
    <div
      data-slot="table-container"
      role="region"
      aria-labelledby={captionId}
      // Focalisable pour défiler avec les flèches.
      tabIndex={0}
      className="relative w-full overflow-x-auto rounded-lg border focus-visible:outline-2 focus-visible:outline-offset-2"
    >
      <table
        data-slot="table"
        className={cn("w-full text-left text-sm", className)}
        {...props}
      >
        <caption id={captionId} className="sr-only">
          {caption}
        </caption>
        {children}
      </table>
    </div>
  );
}

function TableHeader(props: React.ComponentProps<"thead">) {
  return <thead data-slot="table-header" {...props} />;
}

function TableBody(props: React.ComponentProps<"tbody">) {
  return <tbody data-slot="table-body" {...props} />;
}

function TableRow({ className, ...props }: React.ComponentProps<"tr">) {
  return (
    <tr
      data-slot="table-row"
      className={cn(
        "border-b in-data-[slot=table-body]:last:border-b-0 in-data-[slot=table-body]:hover:bg-muted/50",
        className,
      )}
      {...props}
    />
  );
}

/** En-tête de colonne, ou de ligne avec `scope="row"`. */
function TableHead({
  scope = "col",
  className,
  ...props
}: React.ComponentProps<"th">) {
  return (
    <th
      data-slot="table-head"
      scope={scope}
      className={cn(
        "px-4 font-medium",
        scope === "row"
          ? "py-3"
          : "h-10 whitespace-nowrap text-muted-foreground",
        className,
      )}
      {...props}
    />
  );
}

function TableCell({ className, ...props }: React.ComponentProps<"td">) {
  return (
    <td
      data-slot="table-cell"
      className={cn("px-4 py-3", className)}
      {...props}
    />
  );
}

export { Table, TableHeader, TableBody, TableRow, TableHead, TableCell };
