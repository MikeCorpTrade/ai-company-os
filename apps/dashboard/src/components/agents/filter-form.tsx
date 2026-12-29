"use client";

import Form from "next/form";
import { useEffect, useRef } from "react";

type FilterFormProps = Omit<React.ComponentProps<typeof Form>, "ref"> & {
  /** Change avec les filtres de l'URL. */
  version: string;
};

/**
 * Formulaire GET dont les champs suivent l'URL. Next.js le garde en place d'une adresse à l'autre :
 * « Effacer les filtres » ou « Précédent » laisseraient sinon l'ancienne saisie. Le remettre à zéro,
 * plutôt que le recréer, conserve le focus.
 */
export function FilterForm({ version, ...props }: FilterFormProps) {
  const form = useRef<HTMLFormElement>(null);
  const applied = useRef(version);

  useEffect(() => {
    // Pas au premier affichage : une saisie a pu précéder le chargement du JavaScript.
    if (applied.current !== version) {
      applied.current = version;
      form.current?.reset();
    }
  }, [version]);

  return <Form ref={form} {...props} />;
}
