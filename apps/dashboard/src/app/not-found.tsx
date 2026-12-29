import type { Metadata } from "next";
import Link from "next/link";

import { PageMessage } from "@/components/shell/page-message";
import { buttonClassName } from "@/components/ui/button-style";

export const metadata: Metadata = {
  title: "Page introuvable · AI Company OS",
};

export default function NotFound() {
  return (
    <PageMessage
      title="Page introuvable"
      description="Cette adresse ne correspond à aucune page."
      action={
        <Link href="/" className={buttonClassName()}>
          Revenir à la vue d&apos;ensemble
        </Link>
      }
    />
  );
}
