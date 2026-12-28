import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Card, CardHeader, CardTitle } from "./card";

describe("Card", () => {
  it("devient une région quand elle est nommée", () => {
    render(
      <Card aria-labelledby="titre">
        <CardHeader>
          <CardTitle id="titre" level={2}>
            Runs récents
          </CardTitle>
        </CardHeader>
      </Card>,
    );

    expect(
      screen.getByRole("region", { name: "Runs récents" }),
    ).toBeInTheDocument();
  });

  it("reste sans rôle quand elle n'a pas de nom", () => {
    render(<Card>Contenu</Card>);

    expect(screen.queryByRole("region")).not.toBeInTheDocument();
    expect(screen.getByText("Contenu")).not.toHaveAttribute("role");
  });

  it.each([2, 3, 4] as const)("rend un titre de niveau %i", (level) => {
    render(<CardTitle level={level}>Titre</CardTitle>);

    expect(screen.getByRole("heading", { level })).toHaveTextContent("Titre");
  });
});
