import { Overview } from "@/components/overview/overview";
import { getApiBaseUrl, getApiHealth } from "@/lib/api";

// L'état de l'API est lu à chaque requête, jamais figé au build.
export const dynamic = "force-dynamic";

export default async function HomePage() {
  const health = await getApiHealth();
  return <Overview apiUrl={getApiBaseUrl()} health={health} />;
}
