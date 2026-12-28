"use client";
// Composant client : passé dans `render` depuis un Server Component, un `Button` rendu par le
// serveur effacerait en silence le texte du déclencheur (`DialogTrigger`, `MenuTrigger`…).

import * as React from "react";

import {
  buttonClassName,
  type ButtonStyle,
} from "@/components/ui/button-style";
import { cn } from "@/lib/utils";

type ButtonProps = React.ComponentProps<"button"> &
  ButtonStyle & {
    /** Action en cours : le bouton garde le focus et ignore les clics. */
    loading?: boolean;
  };

function Button({
  variant,
  size,
  loading = false,
  className,
  type = "button",
  onClick,
  children,
  ...props
}: ButtonProps) {
  return (
    <button
      data-slot="button"
      type={type}
      className={cn(buttonClassName({ variant, size }), className)}
      {...props}
      {...(loading && { "aria-busy": true, "aria-disabled": true })}
      // Bloque aussi l'envoi du formulaire, y compris avec Entrée dans un champ.
      onClick={loading ? (event) => event.preventDefault() : onClick}
    >
      {loading && (
        <svg
          aria-hidden="true"
          viewBox="0 0 16 16"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          className="animate-spin"
        >
          <circle cx="8" cy="8" r="6" className="opacity-25" />
          <path d="M14 8a6 6 0 0 0-6-6" />
        </svg>
      )}
      {children}
    </button>
  );
}

export { Button };
