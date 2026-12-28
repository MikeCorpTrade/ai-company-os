import { Menu as BaseMenu } from "@base-ui/react/menu";
import * as React from "react";

import { cn } from "@/lib/utils";

/** Menu d'actions : flèches, première lettre, Entrée, Échap et retour du focus. */
const Menu = BaseMenu.Root;
/** Bouton qui ouvre : `<MenuTrigger render={<Button />}>Actions</MenuTrigger>`. */
const MenuTrigger = BaseMenu.Trigger;

const ITEM_CLASS_NAME =
  "flex min-h-8 cursor-pointer items-center rounded-md px-2 py-1.5 text-sm select-none focus-visible:outline-2 focus-visible:-outline-offset-2 data-disabled:cursor-not-allowed data-disabled:opacity-50 data-highlighted:bg-accent";

function MenuContent({ children }: { children: React.ReactNode }) {
  return (
    <BaseMenu.Portal>
      <BaseMenu.Positioner align="end" sideOffset={4} className="z-50">
        <BaseMenu.Popup
          data-slot="menu"
          className="max-h-(--available-height) max-w-(--available-width) min-w-40 origin-(--transform-origin) overflow-y-auto rounded-lg border bg-card p-1 text-card-foreground shadow-lg transition-[scale,opacity] duration-100 outline-none data-ending-style:scale-98 data-ending-style:opacity-0 data-starting-style:scale-98 data-starting-style:opacity-0"
        >
          {children}
        </BaseMenu.Popup>
      </BaseMenu.Positioner>
    </BaseMenu.Portal>
  );
}

type MenuItemProps = {
  /** Action qui détruit ou retire : le libellé doit le dire, la couleur l'appuie. */
  destructive?: boolean;
  disabled?: boolean;
  onClick?: () => void;
  children: React.ReactNode;
};

function MenuItem({ destructive, ...props }: MenuItemProps) {
  return (
    <BaseMenu.Item
      data-slot="menu-item"
      className={cn(ITEM_CLASS_NAME, destructive && "text-destructive")}
      {...props}
    />
  );
}

/** Lien de navigation : `<MenuLink render={<Link href="/agents/1" />}>Ouvrir</MenuLink>`. */
function MenuLink(
  props: Pick<BaseMenu.LinkItem.Props, "href" | "render" | "children">,
) {
  return (
    <BaseMenu.LinkItem
      data-slot="menu-link"
      closeOnClick
      className={ITEM_CLASS_NAME}
      {...props}
    />
  );
}

function MenuSeparator() {
  return <BaseMenu.Separator className="-mx-1 my-1 h-px bg-border" />;
}

export { Menu, MenuTrigger, MenuContent, MenuItem, MenuLink, MenuSeparator };
