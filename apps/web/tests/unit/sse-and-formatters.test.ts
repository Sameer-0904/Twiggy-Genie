import { describe, expect, it } from "vitest";

import { parseOAuthCallbackUrl } from "@/lib/auth";
import { FALLBACK_PLATE_IMAGE, resolveFoodImage } from "@/lib/food-images";
import { formatDietLabel, formatInr, formatToolHumanActivity } from "@/lib/formatters";
import { parseSseFrame } from "@/lib/sse-client";

describe("SSE Frame Parser", () => {
  it("parses tool activity, catalog_results, and done events cleanly", () => {
    const rawCatalog = [
      "event: catalog_results",
      'data: {"source_tool":"get_menu","restaurants":[],"dishes":[{"id":"D0001"}]}',
    ].join("\n");

    const parsed = parseSseFrame(rawCatalog);
    expect(parsed?.event).toBe("catalog_results");
    if (parsed?.event === "catalog_results") {
      expect(parsed.data.source_tool).toBe("get_menu");
      expect(parsed.data.dishes).toHaveLength(1);
    }

    expect(parseSseFrame("event: invalid\ndata: {bad-json")).toBeNull();
    expect(parseSseFrame(": heartbeat")).toBeNull();
  });
});

describe("OAuth Callback Parser & Formatters", () => {
  it("extracts access_token from hash fragment and reports errors cleanly", () => {
    expect(
      parseOAuthCallbackUrl("#access_token=jwt123&token_type=bearer", ""),
    ).toEqual({ accessToken: "jwt123", error: null });

    expect(
      parseOAuthCallbackUrl("", "?error=access_denied&error_description=Cancelled"),
    ).toEqual({ accessToken: null, error: "Cancelled" });
  });

  it("maps dishes and cuisines deterministically to existing local image assets", () => {
    expect(resolveFoodImage("Paneer Biryani (Combo)", "Biryani")).toBe(
      "/images/dishes/paneer-biryani.jpg",
    );
    expect(resolveFoodImage("Mystery Chef Platter", "Chinese")).toBe(
      "/images/cuisines/chinese.jpg",
    );
    expect(resolveFoodImage("Unknown", "Unknown Cuisine")).toBe(FALLBACK_PLATE_IMAGE);
  });

  it("formats INR values, diets, and human tool activity descriptions", () => {
    expect(formatInr(350)).toContain("350");
    expect(formatDietLabel("jain")).toBe("Jain");
    expect(formatToolHumanActivity("preview_order")).toContain("order summary");
  });
});
