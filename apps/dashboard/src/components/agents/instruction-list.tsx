import { DateTime } from "@/components/agents/date-time";
import { TextLink } from "@/components/agents/text-link";
import { EmptyState } from "@/components/ui/empty-state";
import { StatusBadge } from "@/components/ui/status-badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { InstructionSummary } from "@/lib/api";

type InstructionListProps = {
  /** Adresse de la liste. */
  href: string;
  versions: InstructionSummary[];
  activeId: string | null;
};

export function InstructionList({
  href,
  versions,
  activeId,
}: InstructionListProps) {
  if (versions.length === 0) {
    return (
      <EmptyState
        level={2}
        title="Aucune version"
        description="Les versions créées apparaîtront ici, la plus récente d'abord."
      />
    );
  }
  return (
    <Table caption="Versions des instructions">
      <TableHeader>
        <TableRow>
          <TableHead>Version</TableHead>
          <TableHead>État</TableHead>
          <TableHead>Commentaire</TableHead>
          <TableHead>Auteur</TableHead>
          <TableHead>Créée le</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {versions.map(({ id, number, comment, author, createdAt }) => (
          <TableRow key={id}>
            <TableHead scope="row" className="whitespace-nowrap">
              <TextLink href={`${href}/${id}`}>{`Version ${number}`}</TextLink>
            </TableHead>
            <TableCell>
              <VersionState active={id === activeId} />
            </TableCell>
            <TableCell className="min-w-40 wrap-anywhere">
              {comment ?? "Aucun"}
            </TableCell>
            <TableCell>{author}</TableCell>
            <TableCell className="whitespace-nowrap">
              <DateTime value={createdAt} />
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

export function VersionState({ active }: { active: boolean }) {
  return (
    <StatusBadge tone={active ? "success" : "neutral"}>
      {active ? "Active" : "Non active"}
    </StatusBadge>
  );
}
