import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";

const { reducedMotionMock } = vi.hoisted(() => ({
  reducedMotionMock: vi.fn(() => false),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    replace: vi.fn(),
    push: vi.fn(),
  }),
  usePathname: () => "/",
}));

vi.mock("motion/react", async () => {
  const actual = await vi.importActual<typeof import("motion/react")>("motion/react");
  return {
    ...actual,
    useReducedMotion: reducedMotionMock,
  };
});

import { LandingPageView } from "@/components/landing/landing-page-view";
import { restaurantsApi } from "@/lib/api-client";

beforeAll(() => {
  class MockIntersectionObserver {
    observe() {}
    unobserve() {}
    disconnect() {}
  }
  vi.stubGlobal("IntersectionObserver", MockIntersectionObserver);
  vi.stubGlobal("scrollTo", vi.fn());
});

afterEach(() => {
  reducedMotionMock.mockReturnValue(false);
  vi.restoreAllMocks();
});

describe("Phase 6 Landing Page", () => {
  it("renders editorial hero CTAs, footer routes, and live Commerce API showcase", async () => {
    const sampleRestaurant = {
      id: "R001",
      name: "Chaat Hub 1",
      city: "Bengaluru",
      cuisine: "South Indian",
      description: "Signature spices.",
      lat: 12.97,
      lng: 77.59,
      rating: 4.7,
      open_hours: "09:00-23:00",
      is_open: true,
      price_band: 2,
      dish_count: 25,
      veg_dish_count: 20,
      jain_dish_count: 8,
      min_dish_price: 150,
      max_dish_price: 420,
      estimated_travel_minutes: 12,
      estimated_min_eta_minutes: 24,
    };

    vi.spyOn(restaurantsApi, "list").mockResolvedValueOnce({
      items: [sampleRestaurant],
      pagination: {
        page: 1,
        page_size: 4,
        total_items: 1,
        total_pages: 1,
        has_next: false,
        has_prev: false,
      },
    });
    vi.spyOn(restaurantsApi, "getMenu").mockResolvedValueOnce({
      restaurant: sampleRestaurant,
      items: [
        {
          id: "D0001",
          restaurant_id: "R001",
          name: "Mysore Masala Dosa",
          veg_type: "veg",
          jain_friendly: false,
          spice_level: 3,
          allergens: [],
          price: 240,
          prep_minutes: 12,
          rating: 4.8,
          estimated_eta_minutes: 24,
        },
      ],
      total_items: 1,
    });

    await act(async () => {
      render(<LandingPageView />);
    });

    // Hero copy & primary CTAs
    expect(screen.getByRole("heading", { level: 1 }).textContent).toContain("Your cravings.");
    const startLinks = screen.getAllByRole("link", { name: /Start with Genie/i });
    expect(startLinks[0].getAttribute("href")).toBe("/genie");

    const exploreLink = screen.getByRole("link", { name: /Explore how it works/i });
    expect(exploreLink.getAttribute("href")).toBe("#plating-sequence");

    const closingCta = screen.getByRole("link", { name: /Open Twiggy Genie/i });
    expect(closingCta.getAttribute("href")).toBe("/genie");

    // Live public catalog renders real Commerce data
    await waitFor(() => {
      expect(screen.getAllByText("Mysore Masala Dosa").length).toBeGreaterThanOrEqual(1);
      expect(screen.getByText(/Chaat Hub 1 · Bengaluru/)).toBeDefined();
    });
  });

  it("drives interactive simulated Genie showcase without backend transactions", async () => {
    vi.spyOn(restaurantsApi, "list").mockRejectedValueOnce(new Error("Offline in test"));

    await act(async () => {
      render(<LandingPageView />);
    });

    expect(screen.getByText(/Interactive Product Demo · Simulated Data Only/i)).toBeDefined();

    // Switch demo scenario
    fireEvent.click(screen.getByRole("tab", { name: /Strict Jain Safe/i }));
    await waitFor(() => {
      expect(screen.getByText(/Recommend a Jain-friendly dinner under ₹450\./i)).toBeDefined();
    });

    // Run preview -> simulated confirmation flow
    fireEvent.click(screen.getByRole("button", { name: /Preview Order/i }));
    expect(screen.getByText("CNF-DEMO84")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: /Approve Simulation/i }));
    expect(screen.getByText(/Demo Preview Verified \(Simulated Only\)/i)).toBeDefined();

    // Honest offline fallback when Commerce API is unavailable
    await waitFor(() => {
      expect(screen.getByText(/Live catalog temporarily offline/i)).toBeDefined();
    });
  });

  it("renders reduced-motion interactive plate fallback cleanly", async () => {
    reducedMotionMock.mockReturnValue(true);
    vi.spyOn(restaurantsApi, "list").mockRejectedValueOnce(new Error("Offline"));

    await act(async () => {
      render(<LandingPageView />);
    });

    expect(screen.getByText(/Built with verified care/i)).toBeDefined();
    const vesselTab = screen.getAllByRole("button", { name: /01 · Vessel/i })[0];
    fireEvent.click(vesselTab);
    expect(screen.getAllByText("The Artisanal Vessel").length).toBeGreaterThanOrEqual(1);
  });
});
