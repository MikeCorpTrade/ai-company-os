import { Alert } from "@/components/ui/alert";
import { buttonClassName } from "@/components/ui/button-style";

type AgentsUnavailableProps = {
  title: string;
  reason: string;
  /** Adresse de la page, pour la redemander. */
  href: string;
};

export function AgentsUnavailable({
  title,
  reason,
  href,
}: AgentsUnavailableProps) {
  return (
    <div className="flex flex-col items-start gap-4">
      <Alert tone="destructive" title={title} role="alert" className="w-full">
        Motif : {reason}.
      </Alert>
      {/* Lien simple et non `Link` : il recharge la page, même sans JavaScript. */}
      <a href={href} className={buttonClassName({ variant: "outline" })}>
        Réessayer
      </a>
    </div>
  );
}
