type NativeSelectProps = React.ComponentProps<"select"> & {
  emptyLabel: string;
  options: { value: string; label: string }[];
};

/** Liste native : elle marche sans JavaScript, et au clavier comme au doigt. */
export function NativeSelect({
  emptyLabel,
  options,
  ...props
}: NativeSelectProps) {
  return (
    <select
      // React n'applique pas un nouveau `defaultValue` à une liste déjà affichée.
      key={props.defaultValue?.toString()}
      className="h-9 w-full min-w-0 cursor-pointer rounded-md border border-input bg-card px-2 text-base focus-visible:outline-2 focus-visible:outline-offset-2 aria-invalid:border-destructive md:text-sm"
      {...props}
    >
      <option value="">{emptyLabel}</option>
      {options.map(({ value, label }) => (
        <option key={value} value={value}>
          {label}
        </option>
      ))}
    </select>
  );
}
