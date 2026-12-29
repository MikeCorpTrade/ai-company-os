import type { InstructionComparison } from "@/lib/api";

const BLOCKS = {
  equal: { tag: "div", label: "Inchangé", sign: " ", color: "" },
  added: { tag: "ins", label: "Ajouté", sign: "+", color: "text-success" },
  removed: {
    tag: "del",
    label: "Retiré",
    sign: "-",
    color: "text-destructive",
  },
} as const;

/** Différences calculées par l'API. Le signe et le texte masqué portent le sens, pas la couleur. */
export function InstructionDiff({
  comparison: { identical, blocks },
}: {
  comparison: InstructionComparison;
}) {
  if (identical) {
    return <p>Les deux versions ont le même contenu.</p>;
  }
  const hasCarriageReturn = blocks.some(({ lines }) =>
    lines.some((line) => line.includes("\r")),
  );
  return (
    <>
      <div
        role="region"
        aria-label="Différences"
        // Focalisable pour défiler avec les flèches.
        tabIndex={0}
        className="max-h-[70vh] overflow-y-auto rounded-lg border bg-card p-4 font-mono text-sm wrap-anywhere whitespace-pre-wrap focus-visible:outline-2 focus-visible:outline-offset-2"
      >
        {blocks.map(({ type, lines }, index) => {
          const { tag: Tag, label, sign, color } = BLOCKS[type];
          return (
            <Tag key={index} className={`block no-underline ${color}`}>
              <span className="sr-only">{label} : </span>
              {lines.map((line, position) => (
                <span key={position} className="block">
                  {`${sign} ${line.replaceAll("\r", "␍")}`}
                </span>
              ))}
            </Tag>
          );
        })}
      </div>
      <p className="text-sm text-muted-foreground">
        « + » : ligne ajoutée. « - » : ligne retirée.
        {hasCarriageReturn && " « ␍ » : fin de ligne Windows."}
      </p>
    </>
  );
}
