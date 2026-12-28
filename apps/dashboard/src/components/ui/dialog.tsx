import { Dialog as BaseDialog } from "@base-ui/react/dialog";
import * as React from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

/** Dialogue modal : focus piégé, fermeture avec Échap ou un clic extérieur, retour du focus. */
const Dialog = BaseDialog.Root;
/** Bouton qui ouvre : `<DialogTrigger render={<Button />}>Ouvrir</DialogTrigger>`. */
const DialogTrigger = BaseDialog.Trigger;
/** Bouton qui ferme, à placer dans `footer`. */
const DialogClose = BaseDialog.Close;

type DialogContentProps = {
  /** Nom du dialogue, toujours visible. */
  title: string;
  description?: React.ReactNode;
  /** Actions, alignées à droite. Elles restent visibles quand le contenu défile. */
  footer?: React.ReactNode;
  className?: string;
  children?: React.ReactNode;
};

function DialogContent({
  title,
  description,
  footer,
  className,
  children,
}: DialogContentProps) {
  return (
    <BaseDialog.Portal>
      <BaseDialog.Backdrop className="fixed inset-0 z-50 bg-primary/40 transition-opacity duration-150 data-ending-style:opacity-0 data-starting-style:opacity-0 dark:bg-background/80" />
      <BaseDialog.Viewport className="fixed inset-0 z-50 flex items-center justify-center p-4">
        <BaseDialog.Popup
          data-slot="dialog"
          className={cn(
            "relative flex max-h-full w-full max-w-lg flex-col overflow-hidden rounded-xl border bg-card text-card-foreground shadow-lg transition-[scale,opacity] duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 data-ending-style:scale-98 data-ending-style:opacity-0 data-starting-style:scale-98 data-starting-style:opacity-0",
            className,
          )}
        >
          <div className="flex flex-col gap-1.5 p-6 pr-14 pb-4">
            <BaseDialog.Title className="text-lg leading-snug font-semibold text-balance wrap-anywhere">
              {title}
            </BaseDialog.Title>
            {description && (
              <BaseDialog.Description className="text-sm text-muted-foreground">
                {description}
              </BaseDialog.Description>
            )}
          </div>
          {children && (
            <div className="min-h-0 overflow-y-auto px-6 pt-1 pb-6">
              {children}
            </div>
          )}
          {footer && (
            <div className="flex flex-wrap justify-end gap-2 border-t px-6 py-4">
              {footer}
            </div>
          )}
          {/* Dernier dans l'ordre du clavier : à l'ouverture, le focus va au contenu. */}
          <BaseDialog.Close
            render={<Button variant="ghost" size="icon" />}
            aria-label="Fermer"
            className="absolute top-4 right-4 size-8"
          >
            <svg
              aria-hidden="true"
              viewBox="0 0 16 16"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinecap="round"
            >
              <path d="m4 4 8 8m0-8-8 8" />
            </svg>
          </BaseDialog.Close>
        </BaseDialog.Popup>
      </BaseDialog.Viewport>
    </BaseDialog.Portal>
  );
}

export { Dialog, DialogTrigger, DialogClose, DialogContent };
