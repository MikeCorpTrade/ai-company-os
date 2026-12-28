import { Checkbox as BaseCheckbox } from "@base-ui/react/checkbox";
import * as React from "react";

type CheckboxProps = Pick<
  BaseCheckbox.Root.Props,
  | "name"
  | "value"
  | "checked"
  | "defaultChecked"
  | "onCheckedChange"
  | "disabled"
  | "required"
> & {
  label: string;
  description?: string;
};

/** Case à cocher : un choix pris en compte à l'envoi d'un formulaire ou d'un filtre. */
function Checkbox({ label, description, ...props }: CheckboxProps) {
  const id = React.useId();
  return (
    // `[&>input]` : le champ caché reste caché même si la CSP refuse son attribut `style`.
    <label
      data-slot="checkbox"
      className="relative flex min-h-6 w-fit cursor-pointer items-start gap-2.5 text-sm has-data-disabled:cursor-not-allowed has-data-disabled:opacity-50 [&>input]:sr-only"
    >
      <BaseCheckbox.Root
        aria-labelledby={`${id}-label`}
        aria-describedby={description && `${id}-description`}
        className="mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-sm border border-input focus-visible:outline-2 focus-visible:outline-offset-2 data-checked:border-primary data-checked:bg-primary data-checked:text-primary-foreground"
        {...props}
      >
        <BaseCheckbox.Indicator>
          <svg
            aria-hidden="true"
            viewBox="0 0 16 16"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="size-4"
          >
            <path d="m3.5 8.5 3 3 6-7" />
          </svg>
        </BaseCheckbox.Indicator>
      </BaseCheckbox.Root>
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

export { Checkbox };
