import { Navigation } from "@/components/shell/navigation";
import { ThemeSwitcher } from "@/components/theme/theme-switcher";
import type { ThemePreference } from "@/lib/theme";

const CONTENT_ID = "contenu";

type AppShellProps = {
  /** Préférence lue par le serveur dans le cookie. */
  theme: ThemePreference;
  children: React.ReactNode;
};

/**
 * Cadre commun à toutes les pages : menu latéral à partir de `lg`, barre en haut en dessous
 * (tablette et mobile). Un seul balisage, adapté par le CSS : les liens restent visibles et
 * utilisables sans JavaScript.
 */
export function AppShell({ theme, children }: AppShellProps) {
  return (
    <>
      <a
        href={`#${CONTENT_ID}`}
        className="sr-only rounded-md border bg-card text-sm font-medium text-card-foreground focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:px-4 focus:py-2 focus:outline-2 focus:outline-offset-2"
      >
        Aller au contenu
      </a>
      <div className="flex min-h-dvh flex-col lg:flex-row">
        <header className="flex flex-wrap items-center gap-x-6 gap-y-3 border-b bg-card p-4 text-card-foreground lg:sticky lg:top-0 lg:h-dvh lg:w-64 lg:shrink-0 lg:flex-col lg:flex-nowrap lg:items-stretch lg:gap-6 lg:overflow-y-auto lg:border-r lg:border-b-0">
          <p className="font-semibold tracking-tight lg:px-3">AI Company OS</p>
          <Navigation />
          <div className="md:ml-auto lg:mt-auto lg:ml-0">
            <ThemeSwitcher initialTheme={theme} />
          </div>
        </header>
        {/* `tabIndex` : le lien d'évitement y déplace aussi le focus, pas seulement la vue. */}
        <main
          id={CONTENT_ID}
          tabIndex={-1}
          className="min-w-0 flex-1 p-4 outline-none sm:p-8"
        >
          <div className="mx-auto flex max-w-3xl flex-col gap-8">
            {children}
          </div>
        </main>
      </div>
    </>
  );
}
