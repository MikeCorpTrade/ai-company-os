// Fuseau fixe et affiché : le serveur ne connaît pas celui du navigateur.
const DATE_FORMAT = new Intl.DateTimeFormat("fr-FR", {
  dateStyle: "long",
  timeStyle: "short",
  timeZone: "UTC",
});

export function DateTime({ value }: { value: string }) {
  return (
    <time dateTime={value}>{DATE_FORMAT.format(new Date(value))} UTC</time>
  );
}
