import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";

import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "./table";

it("Table : nommée, défilable au clavier, avec des en-têtes de ligne et de colonne", () => {
  render(
    <Table caption="Agents">
      <TableHeader>
        <TableRow>
          <TableHead>Nom</TableHead>
          <TableHead>Statut</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        <TableRow>
          <TableHead scope="row">Agent d&apos;essai</TableHead>
          <TableCell>Hors ligne</TableCell>
        </TableRow>
      </TableBody>
    </Table>,
  );

  expect(screen.getByRole("table", { name: "Agents" })).toBeInTheDocument();
  expect(screen.getByRole("region", { name: "Agents" })).toHaveAttribute(
    "tabindex",
    "0",
  );
  expect(screen.getAllByRole("columnheader")).toHaveLength(2);
  expect(
    screen.getByRole("rowheader", { name: "Agent d'essai" }),
  ).toBeInTheDocument();
  expect(screen.getByRole("cell", { name: "Hors ligne" })).toBeInTheDocument();
});
