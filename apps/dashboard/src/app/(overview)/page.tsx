import type { Metadata } from "next";

import { Overview } from "@/components/overview/overview";
import { getApiHealth } from "@/lib/api";

// L'état de l'API est lu à chaque requête, jamais figé au build.
export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Vue d'ensemble · AI Company OS",
};

export default async function HomePage() {
  return <Overview health={await getApiHealth()} />;
}
