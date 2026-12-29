/** Primitives d'affichage sans interaction : badge, squelette, alerte et état vide. */
import { render, screen } from "@testing-library/react";
import Link from "next/link";
import { describe, expect, it } from "vitest";

import { Alert } from "./alert";
import { EmptyState } from "./empty-state";
import { Skeleton, SkeletonGroup } from "./skeleton";
import { StatusBadge } from "./status-badge";

describe("StatusBadge", () => {
  it("porte l'information par son texte ; la pastille est muette", () => {
    render(<StatusBadge tone="destructive">En erreur</StatusBadge>);

    const badge = screen.getByText("En erreur");
    expect(badge.querySelector('[aria-hidden="true"]')).toBeInTheDocument();
  });
});

describe("Skeleton", () => {
  it("annonce une seule fois le chargement du groupe", () => {
    render(
      <SkeletonGroup>
        <Skeleton data-testid="ligne" />
      </SkeletonGroup>,
    );

    expect(screen.getByRole("status")).toHaveTextContent("Chargement…");
    expect(screen.getByTestId("ligne")).toHaveAttribute("aria-hidden", "true");
  });
});

describe("Alert", () => {
  it.each([
    ["info", "Information"],
    ["success", "Succès"],
    ["warning", "Attention"],
    ["destructive", "Erreur"],
  ] as const)("ton %s : nommé « %s », pas seulement coloré", (tone, name) => {
    render(
      <Alert tone={tone} title="Titre">
        Détail
      </Alert>,
    );

    expect(screen.getByRole("img", { name })).toBeInTheDocument();
    expect(screen.getByText("Titre")).toBeInTheDocument();
    expect(screen.getByText("Détail")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("est annoncée quand l'appelant le demande", () => {
    render(<Alert tone="destructive" role="alert" title="Échec" />);

    expect(screen.getByRole("alert")).toHaveTextContent("Échec");
  });
});

describe("EmptyState", () => {
  it("affiche un titre au niveau choisi, l'explication et l'action", () => {
    render(
      <EmptyState
        level={2}
        title="Aucun agent"
        description="Créez un premier agent."
        action={<Link href="/agents/nouveau">Créer un agent</Link>}
      />,
    );

    expect(
      screen.getByRole("heading", { level: 2, name: "Aucun agent" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Créez un premier agent.")).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "Créer un agent" }),
    ).toBeInTheDocument();
  });
});
