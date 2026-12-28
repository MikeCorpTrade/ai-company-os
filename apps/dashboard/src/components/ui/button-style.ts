import { cn } from "@/lib/utils";

const VARIANTS = {
  primary: "bg-primary text-primary-foreground hover:bg-primary/90",
  secondary:
    "border bg-secondary text-secondary-foreground hover:bg-secondary/70",
  outline:
    "border border-input bg-transparent hover:bg-accent hover:text-accent-foreground",
  ghost: "hover:bg-accent hover:text-accent-foreground",
  destructive:
    "bg-destructive text-destructive-foreground hover:bg-destructive/90",
} as const;

const SIZES = {
  default: "h-9 px-4",
  sm: "h-8 px-3",
  icon: "size-9",
} as const;

type ButtonStyle = {
  variant?: keyof typeof VARIANTS;
  /** `icon` : bouton carré sans texte, à nommer avec `aria-label` ou `Tooltip`. */
  size?: keyof typeof SIZES;
};

/** Apparence d'un bouton, pour l'appliquer aussi à un lien de navigation. */
function buttonClassName({
  variant = "primary",
  size = "default",
}: ButtonStyle = {}) {
  return cn(
    "inline-flex shrink-0 cursor-pointer items-center justify-center gap-2 rounded-md text-sm font-medium whitespace-nowrap transition-colors select-none focus-visible:outline-2 focus-visible:outline-offset-2 disabled:cursor-not-allowed disabled:opacity-50 aria-disabled:not-aria-busy:cursor-not-allowed aria-disabled:not-aria-busy:opacity-50 aria-busy:cursor-progress [&_svg]:size-4 [&_svg]:shrink-0",
    VARIANTS[variant],
    SIZES[size],
  );
}

export { buttonClassName, type ButtonStyle };
