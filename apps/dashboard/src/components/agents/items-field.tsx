"use client";

import { useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Textarea } from "@/components/ui/textarea";
import { fieldError, FIELD_LABELS } from "@/lib/agents";
import type { WriteFailure } from "@/lib/api";

export type Item = { key: number; text: string };

type ItemsFieldProps = {
  /** Nom du champ dans l'API. */
  name: "responsibilities" | "objectives";
  legend: string;
  addLabel: string;
  items: Item[];
  onChange: (items: Item[]) => void;
  failure: WriteFailure | null;
};

/** Liste de textes ; chacun peut tenir sur plusieurs lignes. */
export function ItemsField({
  name,
  legend,
  addLabel,
  items,
  onChange,
  failure,
}: ItemsFieldProps) {
  const addButton = useRef<HTMLButtonElement>(null);
  const [added, setAdded] = useState<number | null>(null);
  // L'API désigne un élément par sa position : après un retrait, ses messages seraient mal placés.
  const [outdated, setOutdated] = useState<WriteFailure | null>(null);
  const current = failure === outdated ? null : failure;
  const listError = fieldError(current, name);

  function add() {
    const key = Math.max(0, ...items.map((item) => item.key)) + 1;
    setAdded(key);
    onChange([...items, { key, text: "" }]);
  }

  function remove(key: number) {
    setOutdated(failure);
    onChange(items.filter((item) => item.key !== key));
    addButton.current?.focus();
  }

  return (
    <fieldset className="flex min-w-0 flex-col gap-4">
      <legend className="mb-1.5 text-sm font-medium">{legend}</legend>
      {items.map(({ key, text }, index) => {
        const label = `${FIELD_LABELS[name]} ${index + 1}`;
        return (
          <div key={key} className="flex flex-wrap items-start gap-2">
            <Field
              label={label}
              error={fieldError(current, `${name}.${index}`)}
              className="min-w-48 flex-1"
            >
              {(control) => (
                <Textarea
                  {...control}
                  value={text}
                  autoFocus={key === added}
                  className="min-h-9"
                  rows={1}
                  onChange={(event) =>
                    onChange(
                      items.map((item) =>
                        item.key === key
                          ? { key, text: event.target.value }
                          : item,
                      ),
                    )
                  }
                />
              )}
            </Field>
            <Button
              variant="ghost"
              className="sm:mt-6.5"
              aria-label={`Retirer : ${label}`}
              onClick={() => remove(key)}
            >
              Retirer
            </Button>
          </div>
        );
      })}
      {listError && <p className="text-sm text-destructive">{listError}</p>}
      <Button ref={addButton} variant="outline" className="w-fit" onClick={add}>
        {addLabel}
      </Button>
    </fieldset>
  );
}
