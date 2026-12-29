import { PageMessage } from "@/components/shell/page-message";
import { Button } from "@/components/ui/button";

type ErrorMessageProps = {
  error: unknown;
  retry: () => void;
};

/**
 * Le message de l'erreur n'est jamais affiché : il peut contenir un détail interne. Seule la
 * référence de Next.js l'est ; elle permet de retrouver l'erreur dans les journaux du serveur.
 */
export function ErrorMessage({ error, retry }: ErrorMessageProps) {
  const digest =
    error instanceof Error && "digest" in error ? String(error.digest) : "";

  return (
    <div role="alert">
      <PageMessage
        title="Une erreur est survenue"
        description={
          digest
            ? `La page n'a pas pu s'afficher. Référence : ${digest}`
            : "La page n'a pas pu s'afficher."
        }
        action={<Button onClick={() => retry()}>Réessayer</Button>}
      />
    </div>
  );
}
