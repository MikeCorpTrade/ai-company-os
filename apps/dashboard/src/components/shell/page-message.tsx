type PageMessageProps = {
  title: string;
  description: string;
  /** Moyen de sortir de cet état. */
  action: React.ReactNode;
};

/** Message qui remplace toute la page : page introuvable, erreur. */
export function PageMessage({ title, description, action }: PageMessageProps) {
  return (
    <div className="flex flex-col items-start gap-6">
      <div>
        <h1 className="text-3xl font-semibold tracking-tight">{title}</h1>
        <p className="mt-1 text-muted-foreground">{description}</p>
      </div>
      {action}
    </div>
  );
}
