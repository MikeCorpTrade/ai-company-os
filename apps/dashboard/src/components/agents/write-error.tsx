"use client";

import { useEffect, useRef } from "react";

import { Alert } from "@/components/ui/alert";
import { describeFailure } from "@/lib/agents";
import type { WriteFailure } from "@/lib/api";

type WriteErrorProps = {
  failure: WriteFailure;
  /** Suite possible : liens pour vérifier ou recharger. */
  children?: React.ReactNode;
};

/** Résumé d'un échec. Le focus va au premier champ fautif du formulaire, sinon au résumé. */
export function WriteError({ failure, children }: WriteErrorProps) {
  const ref = useRef<HTMLDivElement>(null);
  const { title, text, details } = describeFailure(failure);

  useEffect(() => {
    const field = ref.current
      ?.closest("form")
      ?.querySelector<HTMLElement>('[aria-invalid="true"]');
    (field ?? ref.current)?.focus();
  }, [failure]);

  return (
    <Alert
      ref={ref}
      tone="destructive"
      role="alert"
      tabIndex={-1}
      title={title}
      className="focus-visible:outline-2 focus-visible:outline-offset-2"
    >
      <p>{text}</p>
      {details.length > 0 && (
        <ul className="mt-1 list-disc pl-5">
          {details.map((detail) => (
            <li key={detail}>{detail}</li>
          ))}
        </ul>
      )}
      {children && <p className="mt-2 flex flex-wrap gap-4">{children}</p>}
    </Alert>
  );
}

/** Lien simple : il recharge vraiment la page, sans passer par le cache du navigateur. */
export function CheckLink({
  href,
  newTab = false,
  children,
}: {
  href: string;
  newTab?: boolean;
  children: string;
}) {
  return (
    <a
      href={href}
      {...(newTab && { target: "_blank", rel: "noreferrer" })}
      className="text-foreground underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2"
    >
      {children}
      {newTab && " (nouvel onglet)"}
    </a>
  );
}
