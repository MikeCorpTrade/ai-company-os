"use client";

import { CSPProvider } from "@base-ui/react/csp-provider";
import { Select as BaseSelect } from "@base-ui/react/select";
import * as React from "react";

import { cn } from "@/lib/utils";

type SelectItem = { value: string; label: string; disabled?: boolean };

type SelectProps = Pick<
  React.ComponentProps<"button">,
  "aria-label" | "aria-describedby" | "aria-invalid" | "className"
> & {
  items: readonly SelectItem[];
  /** Fourni par `Field`, qui donne aussi son nom à la liste. Sinon, passer `aria-label`. */
  id?: string;
  name?: string;
  value?: string | null;
  defaultValue?: string;
  onValueChange?: (value: string | null) => void;
  placeholder?: string;
  required?: boolean;
  disabled?: boolean;
};

/** Liste de choix : un seul choix parmi des options connues. */
function Select({
  items,
  id,
  name,
  value,
  defaultValue,
  onValueChange,
  placeholder = "Choisir…",
  required,
  disabled,
  className,
  ...triggerProps
}: SelectProps) {
  return (
    // Sans ce réglage, Base UI injecte une balise <style>, refusée par une CSP stricte.
    <CSPProvider disableStyleElements>
      {/* `[&_input]` : le champ caché reste caché même si la CSP refuse son attribut `style`. */}
      <div data-slot="select" className="min-w-0 [&_input]:sr-only">
        <BaseSelect.Root
          items={items}
          id={id}
          name={name}
          value={value}
          defaultValue={defaultValue}
          onValueChange={(nextValue) => onValueChange?.(nextValue)}
          required={required}
          disabled={disabled}
        >
          <BaseSelect.Trigger
            className={cn(
              "flex h-9 w-full cursor-pointer items-center justify-between gap-2 rounded-md border border-input bg-transparent px-3 text-left text-base select-none focus-visible:outline-2 focus-visible:outline-offset-2 aria-invalid:border-destructive data-disabled:cursor-not-allowed data-disabled:opacity-50 md:text-sm",
              className,
            )}
            {...triggerProps}
          >
            <BaseSelect.Value
              placeholder={placeholder}
              className="truncate data-placeholder:text-muted-foreground"
            />
            <BaseSelect.Icon className="shrink-0 text-muted-foreground">
              <svg
                aria-hidden="true"
                viewBox="0 0 16 16"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.5"
                strokeLinecap="round"
                strokeLinejoin="round"
                className="size-4"
              >
                <path d="m4.5 6.25 3.5 3.5 3.5-3.5" />
              </svg>
            </BaseSelect.Icon>
          </BaseSelect.Trigger>
          <BaseSelect.Portal>
            <BaseSelect.Positioner
              alignItemWithTrigger={false}
              align="start"
              sideOffset={4}
              className="z-50"
            >
              <BaseSelect.Popup className="max-h-[min(20rem,var(--available-height))] max-w-(--available-width) min-w-(--anchor-width) origin-(--transform-origin) overflow-y-auto rounded-lg border bg-card p-1 text-card-foreground shadow-lg transition-[scale,opacity] duration-100 outline-none data-ending-style:scale-98 data-ending-style:opacity-0 data-starting-style:scale-98 data-starting-style:opacity-0">
                {items.map((item) => (
                  <BaseSelect.Item
                    key={item.value}
                    value={item.value}
                    disabled={item.disabled}
                    className="flex min-h-8 cursor-pointer items-center justify-between gap-3 rounded-md px-2 py-1.5 text-sm select-none focus-visible:outline-2 focus-visible:-outline-offset-2 data-disabled:cursor-not-allowed data-disabled:opacity-50 data-highlighted:bg-accent"
                  >
                    <BaseSelect.ItemText className="min-w-0 wrap-anywhere">
                      {item.label}
                    </BaseSelect.ItemText>
                    <BaseSelect.ItemIndicator className="shrink-0">
                      <svg
                        aria-hidden="true"
                        viewBox="0 0 16 16"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="1.5"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        className="size-4"
                      >
                        <path d="m3.5 8.5 3 3 6-7" />
                      </svg>
                    </BaseSelect.ItemIndicator>
                  </BaseSelect.Item>
                ))}
              </BaseSelect.Popup>
            </BaseSelect.Positioner>
          </BaseSelect.Portal>
        </BaseSelect.Root>
      </div>
    </CSPProvider>
  );
}

export { Select, type SelectItem };
