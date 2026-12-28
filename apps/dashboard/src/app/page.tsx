import { Overview } from "@/components/overview/overview";
import { ThemeSwitcher } from "@/components/theme/theme-switcher";
import { getApiHealth } from "@/lib/api";
import { getThemePreference } from "@/lib/theme-server";

// L'état de l'API est lu à chaque requête, jamais figé au build.
export const dynamic = "force-dynamic";

export default async function HomePage() {
  const [health, theme] = await Promise.all([
    getApiHealth(),
    getThemePreference(),
  ]);
  return (
    <Overview
      health={health}
      actions={<ThemeSwitcher initialTheme={theme} />}
    />
  );
}
