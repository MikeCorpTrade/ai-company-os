import * as React from "react";

import { cn } from "@/lib/utils";

/** Champ d'une ligne. À placer dans `Field`, qui lui donne son nom et son message d'erreur. */
function Input({ className, ...props }: React.ComponentProps<"input">) {
  return (
    <input
      data-slot="input"
      className={cn(
        // 16 px sur petit écran : iOS zoome sur les champs plus petits.
        "h-9 w-full min-w-0 rounded-md border border-input bg-transparent px-3 text-base placeholder:text-muted-foreground focus-visible:outline-2 focus-visible:outline-offset-2 disabled:cursor-not-allowed disabled:opacity-50 aria-invalid:border-destructive md:text-sm",
        className,
      )}
      {...props}
    />
  );
}

export { Input };
