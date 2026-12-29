import { PageMessage } from "@/components/shell/page-message";
import { TextLink } from "@/components/agents/text-link";

export default function InstructionsNotFound() {
  return (
    <PageMessage
      title="Page introuvable"
      description="Aucun agent ou aucune version d'instructions ne correspond à cette adresse."
      action={<TextLink href="/agents">Voir tous les agents</TextLink>}
    />
  );
}
