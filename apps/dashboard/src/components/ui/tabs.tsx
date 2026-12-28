import { Tabs as BaseTabs } from "@base-ui/react/tabs";
import * as React from "react";

type TabsProps = Pick<
  BaseTabs.Root.Props,
  "value" | "defaultValue" | "onValueChange"
> & { children: React.ReactNode };

/** Onglets : les flèches déplacent le focus, Entrée ou Espace affiche le panneau. */
function Tabs(props: TabsProps) {
  return (
    <BaseTabs.Root
      data-slot="tabs"
      className="flex min-w-0 flex-col gap-4"
      {...props}
    />
  );
}

type TabsListProps = {
  /** Nom du groupe d'onglets pour les lecteurs d'écran. */
  label: string;
  children: React.ReactNode;
};

/** Sur petit écran, la rangée d'onglets défile au lieu de déborder de la page. */
function TabsList({ label, children }: TabsListProps) {
  return (
    <BaseTabs.List
      data-slot="tabs-list"
      aria-label={label}
      className="flex overflow-x-auto border-b"
    >
      {children}
    </BaseTabs.List>
  );
}

type TabProps = { value: string; disabled?: boolean; children: string };

function Tab(props: TabProps) {
  return (
    <BaseTabs.Tab
      data-slot="tab"
      className="h-10 shrink-0 cursor-pointer rounded-t-md border-b-2 border-transparent px-3 text-sm font-medium whitespace-nowrap text-muted-foreground transition-colors select-none hover:text-foreground focus-visible:outline-2 focus-visible:-outline-offset-2 data-active:border-primary data-active:text-foreground data-disabled:cursor-not-allowed data-disabled:opacity-50"
      {...props}
    />
  );
}

type TabPanelProps = { value: string; children: React.ReactNode };

function TabPanel(props: TabPanelProps) {
  return (
    <BaseTabs.Panel
      data-slot="tab-panel"
      className="rounded-md focus-visible:outline-2 focus-visible:outline-offset-2"
      {...props}
    />
  );
}

export { Tabs, TabsList, Tab, TabPanel };
