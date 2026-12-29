import Link from "next/link";

import { PageMessage } from "@/components/shell/page-message";
import { buttonClassName } from "@/components/ui/button-style";

export default function AgentNotFound() {
  return (
    <PageMessage
      title="Agent introuvable"
      description="Aucun agent ne correspond à cette adresse."
      action={
        <Link href="/agents" className={buttonClassName()}>
          Voir tous les agents
        </Link>
      }
    />
  );
}
