import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Overview } from "./overview";

const CHECKED_AT = "2026-12-22T10:00:00.000Z";

describe("Overview", () => {
  it("affiche le titre et une API joignable", () => {
    render(<Overview health={{ status: "up", checkedAt: CHECKED_AT }} />);

    expect(
      screen.getByRole("heading", { level: 1, name: "Vue d'ensemble" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("API joignable");
    expect(screen.queryByText(/localhost|http:/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Motif/)).not.toBeInTheDocument();
  });

  it("affiche une API injoignable avec son motif", () => {
    render(
      <Overview
        health={{ status: "down", checkedAt: CHECKED_AT, reason: "HTTP 503" }}
      />,
    );

    expect(screen.getByRole("status")).toHaveTextContent("API injoignable");
    expect(screen.getByText("Motif : HTTP 503")).toBeInTheDocument();
  });
});
