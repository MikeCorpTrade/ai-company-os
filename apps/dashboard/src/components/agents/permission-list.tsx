"use client";

import { useRef, useState } from "react";

import { revokePermissionAction } from "@/app/agents/actions";
import { Confirmation } from "@/components/agents/confirmation";
import { DateTime } from "@/components/agents/date-time";
import { ReasonDialog } from "@/components/agents/reason-dialog";
import { useReady, useWrite } from "@/components/agents/use-write";
import { Button } from "@/components/ui/button";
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
import type { Permission } from "@/lib/api";

type PermissionListProps = {
  agentId: string;
  permissions: Permission[];
  /** Descriptions du catalogue, par capacité. */
  descriptions: Record<string, string>;
};

const nameOf = ({ capability, businessUnit }: Permission) =>
  `${capability} dans ${businessUnit}`;

export function PermissionList({
  agentId,
  permissions,
  descriptions,
}: PermissionListProps) {
  const ready = useReady();
  const { write, reset, pending, failure } = useWrite();
  const [target, setTarget] = useState<Permission | null>(null);
  const [opening, setOpening] = useState(0);
  const [open, setOpen] = useState(false);
  const [revoked, setRevoked] = useState<Permission | null>(null);
  const confirmation = useRef<HTMLParagraphElement>(null);

  async function revoke(permission: Permission, reason: string) {
    if (await write(revokePermissionAction, agentId, permission.id, reason)) {
      reset();
      setRevoked(permission);
      setOpen(false);
    }
  }

  return (
    <>
      {revoked && (
        <Confirmation ref={confirmation}>
          Permission révoquée : {nameOf(revoked)}.
        </Confirmation>
      )}
      {permissions.length === 0 ? (
        <EmptyState
          level={3}
          title="Aucune permission"
          description="Toute action de cet agent est refusée."
        />
      ) : (
        <Table caption="Permissions de l'agent">
          <TableHeader>
            <TableRow>
              <TableHead>Capacité</TableHead>
              <TableHead>Business Unit</TableHead>
              <TableHead>Accordée</TableHead>
              <TableHead>État</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {permissions.map((permission) => (
              <TableRow key={permission.id}>
                <TableHead scope="row" className="min-w-40 wrap-anywhere">
                  {permission.capability}
                  <span className="block font-normal text-muted-foreground">
                    {descriptions[permission.capability] ??
                      "Absente du catalogue : refusée."}
                  </span>
                </TableHead>
                <TableCell>{permission.businessUnit}</TableCell>
                <TableCell className="min-w-40 wrap-anywhere">
                  <DateTime value={permission.grantedAt} /> par{" "}
                  {permission.grantedBy}
                  <span className="block text-muted-foreground">
                    {permission.grantReason}
                  </span>
                </TableCell>
                <TableCell className="min-w-40 wrap-anywhere">
                  {permission.revokedAt ? (
                    <>
                      <StatusBadge tone="neutral">Révoquée</StatusBadge>
                      <span className="mt-1 block text-muted-foreground">
                        <DateTime value={permission.revokedAt} />
                        {" : "}
                        {permission.revokeReason}
                      </span>
                    </>
                  ) : (
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={!ready}
                      aria-label={`Révoquer ${nameOf(permission)}`}
                      onClick={() => {
                        reset();
                        setTarget(permission);
                        setOpening((count) => count + 1);
                        setOpen(true);
                      }}
                    >
                      Révoquer
                    </Button>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
      {target && (
        <ReasonDialog
          key={opening}
          open={open}
          title="Révoquer cette permission ?"
          description={`${nameOf(target)}. L'agent la perd dès sa prochaine action.`}
          confirmLabel="Révoquer la permission"
          destructive
          loading={pending}
          failure={failure}
          finalFocus={() => confirmation.current}
          onClose={() => setOpen(false)}
          onConfirm={(reason) => void revoke(target, reason)}
        />
      )}
    </>
  );
}
