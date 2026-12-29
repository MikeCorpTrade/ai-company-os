/** Résultat d'une action, ciblé par le focus quand le bouton d'origine a disparu. */
export function Confirmation({
  ref,
  children,
}: {
  ref: React.Ref<HTMLParagraphElement>;
  children: React.ReactNode;
}) {
  return (
    <p
      ref={ref}
      tabIndex={-1}
      className="w-fit text-sm wrap-anywhere focus-visible:outline-2 focus-visible:outline-offset-2"
    >
      {children}
    </p>
  );
}
