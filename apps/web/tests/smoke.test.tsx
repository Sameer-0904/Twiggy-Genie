import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import HomePage from "@/app/(marketing)/page";

describe("Phase 0 Web Shell", () => {
  it("renders the Twiggy Genie heading", () => {
    render(<HomePage />);
    expect(screen.getByRole("heading", { name: "Twiggy Genie" })).toBeDefined();
  });
});
