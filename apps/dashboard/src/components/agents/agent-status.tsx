import { StatusBadge } from "@/components/ui/status-badge";
import { STATUS_TEXTS } from "@/lib/agents";
import type { AgentStatus as Status } from "@/lib/api";

/** Statut runtime, tel que calculé par le backend. */
export function AgentStatus({ status }: { status: Status }) {
  const { label, tone } = STATUS_TEXTS[status];
  return <StatusBadge tone={tone}>{label}</StatusBadge>;
}
