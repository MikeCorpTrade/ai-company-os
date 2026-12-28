import { Switch as BaseSwitch } from "@base-ui/react/switch";
import * as React from "react";

type SwitchProps = Pick<
  BaseSwitch.Root.Props,
  "name" | "checked" | "defaultChecked" | "onCheckedChange" | "disabled"
> & {
  label: string;
  description?: string;
};

/** Interrupteur : un réglage appliqué tout de suite, sans bouton d'envoi. */
function Switch({ label, description, ...props }: SwitchProps) {
  const id = React.useId();
  return (
    // `[&>input]` : le champ caché reste caché même si la CSP refuse son attribut `style`.
    <label
      data-slot="switch"
      className="relative flex min-h-6 w-fit cursor-pointer items-start gap-3 text-sm has-data-disabled:cursor-not-allowed has-data-disabled:opacity-50 [&>input]:sr-only"
    >
      <BaseSwitch.Root
        aria-labelledby={`${id}-label`}
        aria-describedby={description && `${id}-description`}
        className="flex h-6 w-10 shrink-0 items-center rounded-full border border-input p-0.5 transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 data-checked:border-primary data-checked:bg-primary"
        {...props}
      >
        <BaseSwitch.Thumb className="size-4 rounded-full bg-input transition-[translate,background-color] data-checked:translate-x-4.5 data-checked:bg-primary-foreground" />
      </BaseSwitch.Root>
      <span className="flex min-w-0 flex-col pt-0.5">
        <span id={`${id}-label`} className="font-medium">
          {label}
        </span>
        {description && (
          <span id={`${id}-description`} className="text-muted-foreground">
            {description}
          </span>
        )}
      </span>
    </label>
  );
}

export { Switch };
