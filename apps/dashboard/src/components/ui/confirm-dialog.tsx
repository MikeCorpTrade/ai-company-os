"use client";

import { AlertDialog } from "@base-ui/react/alert-dialog";
import * as React from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";

type ConfirmDialogProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  /** Conséquences de l'action. */
  description: React.ReactNode;
  /** Champ demandé avant de confirmer, par exemple un motif. */
  children?: React.ReactNode;
  /** Verbe de l'action : « Supprimer l'agent », pas « OK ». */
  confirmLabel: string;
  cancelLabel?: string;
  destructive?: boolean;
  /** Action en cours : le dialogue reste ouvert et ne peut plus être fermé. */
  loading?: boolean;
  /** Échec de l'action, annoncé dans le dialogue. */
  error?: string;
  /** Élément à cibler à la fermeture quand le bouton d'origine a disparu ; `null` : ce bouton. */
  finalFocus?: () => HTMLElement | null;
  /** Lance l'action. L'appelant ferme le dialogue quand elle a réussi. */
  onConfirm: () => void;
};

/** Confirmation explicite. Un clic extérieur ne ferme pas ; Échap annule. */
function ConfirmDialog({
  open,
  onOpenChange,
  title,
  description,
  children,
  confirmLabel,
  cancelLabel = "Annuler",
  destructive = false,
  loading = false,
  error,
  finalFocus,
  onConfirm,
}: ConfirmDialogProps) {
  const cancelRef = React.useRef<HTMLButtonElement>(null);

  return (
    <AlertDialog.Root
      open={open}
      onOpenChange={(nextOpen) => {
        if (!loading) {
          onOpenChange(nextOpen);
        }
      }}
    >
      <AlertDialog.Portal>
        <AlertDialog.Backdrop className="fixed inset-0 z-50 bg-primary/40 transition-opacity duration-150 data-ending-style:opacity-0 data-starting-style:opacity-0 dark:bg-background/80" />
        <AlertDialog.Viewport className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <AlertDialog.Popup
            data-slot="confirm-dialog"
            // Le choix sans risque d'abord, sauf si un champ est à remplir.
            initialFocus={children ? undefined : cancelRef}
            finalFocus={finalFocus}
            className="flex max-h-full w-full max-w-md flex-col gap-5 overflow-y-auto rounded-xl border bg-card p-6 text-card-foreground shadow-lg transition-[scale,opacity] duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 data-ending-style:scale-98 data-ending-style:opacity-0 data-starting-style:scale-98 data-starting-style:opacity-0"
          >
            <div className="flex flex-col gap-1.5">
              <AlertDialog.Title className="text-lg leading-snug font-semibold text-balance wrap-anywhere">
                {title}
              </AlertDialog.Title>
              <AlertDialog.Description className="text-sm wrap-anywhere text-muted-foreground">
                {description}
              </AlertDialog.Description>
            </div>
            {children}
            {error && <Alert tone="destructive" role="alert" title={error} />}
            <div className="flex flex-wrap justify-end gap-2">
              <AlertDialog.Close
                ref={cancelRef}
                disabled={loading}
                render={<Button variant="outline" />}
              >
                {cancelLabel}
              </AlertDialog.Close>
              <Button
                variant={destructive ? "destructive" : "primary"}
                loading={loading}
                onClick={onConfirm}
              >
                {confirmLabel}
              </Button>
            </div>
          </AlertDialog.Popup>
        </AlertDialog.Viewport>
      </AlertDialog.Portal>
    </AlertDialog.Root>
  );
}

export { ConfirmDialog };
