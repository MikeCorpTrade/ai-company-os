"use client";

import { useRef, useState } from "react";

import { changeAgentStateAction } from "@/app/agents/actions";
import { Confirmation } from "@/components/agents/confirmation";
import { ReasonDialog } from "@/components/agents/reason-dialog";
import { useReady, useWrite } from "@/components/agents/use-write";
import { Button } from "@/components/ui/button";
import type { AgentState, StateChange } from "@/lib/api";

const CHANGES: Record<
  StateChange,
  {
    result: AgentState;
    done: string;
    title: string;
    description: string;
    confirmLabel: string;
  }
> = {
  disable: {
    result: "disabled",
    done: "L'agent est maintenant désactivé.",
    title: "Désactiver cet agent ?",
    description:
      "Il ne pourra plus agir ni recevoir de travail. Son profil et ses permissions sont conservés, et vous pourrez le réactiver.",
    confirmLabel: "Désactiver l'agent",
  },
  enable: {
    result: "active",
    done: "L'agent est de nouveau actif.",
    title: "Réactiver cet agent ?",
    description:
      "Il retrouvera ses permissions actuelles. Aucun travail n'est relancé.",
    confirmLabel: "Réactiver l'agent",
  },
  delete: {
    result: "deleted",
    done: "L'agent a été supprimé.",
    title: "Supprimer cet agent ?",
    description:
      "Cette action est définitive : l'agent ne pourra plus être modifié ni réactivé. Sa fiche et son historique restent consultables.",
    confirmLabel: "Supprimer l'agent",
  },
};

export function LifecycleActions({
  agentId,
  state,
}: {
  agentId: string;
  state: AgentState;
}) {
  const ready = useReady();
  const { write, reset, pending, failure } = useWrite();
  const [change, setChange] = useState<StateChange>("disable");
  // Une clé par ouverture : le motif d'un dialogue annulé n'est pas repris.
  const [opening, setOpening] = useState(0);
  const [open, setOpen] = useState(false);
  const [done, setDone] = useState<StateChange | null>(null);
  const confirmation = useRef<HTMLParagraphElement>(null);
  const { title, description, confirmLabel } = CHANGES[change];

  function ask(next: StateChange) {
    reset();
    setChange(next);
    setOpening((count) => count + 1);
    setOpen(true);
  }

  async function confirm(reason: string) {
    if (await write(changeAgentStateAction, agentId, change, reason)) {
      reset();
      setDone(change);
      setOpen(false);
    }
  }

  return (
    <>
      {done && CHANGES[done].result === state && (
        <Confirmation ref={confirmation}>{CHANGES[done].done}</Confirmation>
      )}
      {state !== "deleted" && (
        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            disabled={!ready}
            onClick={() => ask(state === "active" ? "disable" : "enable")}
          >
            {state === "active" ? "Désactiver" : "Réactiver"}
          </Button>
          <Button
            variant="outline"
            disabled={!ready}
            onClick={() => ask("delete")}
          >
            Supprimer
          </Button>
        </div>
      )}
      <ReasonDialog
        key={opening}
        open={open}
        title={title}
        description={description}
        confirmLabel={confirmLabel}
        destructive={change === "delete"}
        loading={pending}
        failure={failure}
        finalFocus={() => confirmation.current}
        onClose={() => setOpen(false)}
        onConfirm={(reason) => void confirm(reason)}
      />
    </>
  );
}
