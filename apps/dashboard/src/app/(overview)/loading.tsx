import { Skeleton, SkeletonGroup } from "@/components/ui/skeleton";

/** Affiché dans le shell pendant que le serveur prépare la page. */
export default function Loading() {
  return (
    <SkeletonGroup label="Chargement de la page…">
      <Skeleton className="h-9 w-64 max-w-full" />
      <Skeleton className="mt-8 h-44 rounded-xl" />
    </SkeletonGroup>
  );
}
