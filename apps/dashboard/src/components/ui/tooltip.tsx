import { Tooltip as BaseTooltip } from "@base-ui/react/tooltip";
import * as React from "react";

type TooltipProps = {
  /** Nom du bouton : affiché dans l'infobulle et donné aux lecteurs d'écran. */
  label: string;
  /** Bouton sans texte visible. */
  children: React.ReactElement;
};

/**
 * Montre le nom d'un bouton réduit à une icône, au survol et au focus. Rien d'important ne doit
 * n'être que là : une infobulle ne s'affiche pas sur un écran tactile.
 */
function Tooltip({ label, children }: TooltipProps) {
  return (
    <BaseTooltip.Root>
      <BaseTooltip.Trigger render={children} aria-label={label} />
      <BaseTooltip.Portal>
        <BaseTooltip.Positioner sideOffset={6} className="z-50">
          <BaseTooltip.Popup
            data-slot="tooltip"
            className="max-w-(--available-width) origin-(--transform-origin) rounded-md bg-primary px-2.5 py-1 text-xs text-primary-foreground transition-[scale,opacity] duration-100 data-ending-style:scale-98 data-ending-style:opacity-0 data-starting-style:scale-98 data-starting-style:opacity-0"
          >
            {label}
          </BaseTooltip.Popup>
        </BaseTooltip.Positioner>
      </BaseTooltip.Portal>
    </BaseTooltip.Root>
  );
}

export { Tooltip };
