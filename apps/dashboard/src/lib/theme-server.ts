import { cookies } from "next/headers";

import {
  parseThemePreference,
  THEME_COOKIE,
  type ThemePreference,
} from "@/lib/theme";

/** Préférence de thème de la requête en cours (Server Components uniquement). */
export async function getThemePreference(): Promise<ThemePreference> {
  const cookieStore = await cookies();
  return parseThemePreference(cookieStore.get(THEME_COOKIE)?.value);
}
