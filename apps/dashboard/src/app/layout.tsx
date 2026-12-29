import type { Metadata, Viewport } from "next";

import { AppShell } from "@/components/shell/app-shell";
import { themeClassName } from "@/lib/theme";
import { getThemePreference } from "@/lib/theme-server";

import "./globals.css";

export const metadata: Metadata = {
  title: "AI Company OS",
  description: "Dashboard CEO d'AI Company OS",
};

// Balise <meta name="color-scheme"> : fond correct avant même l'arrivée de la feuille de style.
export async function generateViewport(): Promise<Viewport> {
  const theme = await getThemePreference();
  return { colorScheme: theme === "system" ? "light dark" : theme };
}

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const theme = await getThemePreference();
  return (
    <html lang="fr" className={themeClassName(theme)}>
      <body className="antialiased">
        <AppShell theme={theme}>{children}</AppShell>
      </body>
    </html>
  );
}
