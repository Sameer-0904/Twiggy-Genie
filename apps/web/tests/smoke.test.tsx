import { StrictMode } from "react";
import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const replaceMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    replace: replaceMock,
    push: vi.fn(),
  }),
}));

import AuthCallbackPage from "@/app/(auth)/auth/callback/page";
import LoginPage from "@/app/(auth)/login/page";
import { ApiRequestError, authApi, usersApi } from "@/lib/api-client";
import { getStoredAccessToken, setStoredAccessToken } from "@/lib/auth";
import { authActions } from "@/stores/auth-store";

afterEach(() => {
  authActions.resetForTest();
  window.history.replaceState(null, "", "/");
  vi.restoreAllMocks();
  replaceMock.mockReset();
});

describe("Authentication Entrypoint", () => {
  it("renders the Google-only login flow", () => {
    render(<LoginPage />);
    expect(screen.getByRole("heading", { name: /Sign in to dine/i })).toBeDefined();
    expect(screen.getByRole("button", { name: /Continue with Google/i })).toBeDefined();
  });

  it("preserves OAuth hash token across React StrictMode double-mount in dev", async () => {
    window.history.replaceState(null, "", "/auth/callback#access_token=jwt-strict-123");
    const loginSpy = vi
      .spyOn(authActions, "completeOAuthLogin")
      .mockResolvedValueOnce(undefined);

    render(
      <StrictMode>
        <AuthCallbackPage />
      </StrictMode>,
    );

    await waitFor(() => {
      expect(loginSpy).toHaveBeenCalledTimes(1);
      expect(loginSpy).toHaveBeenCalledWith("jwt-strict-123");
      expect(replaceMock).toHaveBeenCalledWith("/genie");
    });
  });

  it("stores multi-day backend session_token and preserves token on transient network errors", async () => {
    vi.spyOn(authApi, "syncSession").mockResolvedValueOnce({
      id: "u-1",
      email: "a@b.com",
      full_name: "Aarav",
      avatar_url: null,
      auth_provider: "google",
      is_eval_user: false,
      diet: "veg",
      allergens: [],
      city: "Bengaluru",
      default_budget: 500,
      session_token: "twiggy-72h-session-jwt",
      expires_in_seconds: 259200,
    });
    vi.spyOn(usersApi, "getProfile").mockResolvedValueOnce({
      id: "u-1",
      email: "a@b.com",
      full_name: "Aarav",
      avatar_url: null,
      auth_provider: "google",
      is_eval_user: false,
      diet: "veg",
      allergens: [],
      city: "Bengaluru",
      default_budget: 500,
      addresses: [],
    });

    await authActions.completeOAuthLogin("short-supabase-jwt");
    expect(getStoredAccessToken()).toBe("twiggy-72h-session-jwt");

    authActions.resetForTest();
    setStoredAccessToken("twiggy-72h-session-jwt");
    vi.spyOn(usersApi, "getProfile").mockRejectedValueOnce(new TypeError("Failed to fetch"));
    expect(await authActions.bootstrap()).toBe(false);
    expect(getStoredAccessToken()).toBe("twiggy-72h-session-jwt");

    vi.spyOn(usersApi, "getProfile").mockRejectedValueOnce(
      new ApiRequestError("Expired", { status: 401, code: "AUTHENTICATION_ERROR" }),
    );
    expect(await authActions.bootstrap()).toBe(false);
    expect(getStoredAccessToken()).toBeNull();
  });

  it("authenticates immediately from cached profile without blocking on network", async () => {
    vi.spyOn(authApi, "syncSession").mockResolvedValueOnce({
      id: "u-1",
      email: "a@b.com",
      full_name: "Aarav",
      avatar_url: null,
      auth_provider: "google",
      is_eval_user: false,
      diet: "veg",
      allergens: [],
      city: "Bengaluru",
      default_budget: 500,
      session_token: "cached-jwt",
      expires_in_seconds: 259200,
    });
    vi.spyOn(usersApi, "getProfile").mockResolvedValue({
      id: "u-1",
      email: "a@b.com",
      full_name: "Aarav",
      avatar_url: null,
      auth_provider: "google",
      is_eval_user: false,
      diet: "veg",
      allergens: [],
      city: "Bengaluru",
      default_budget: 500,
      addresses: [],
    });

    await authActions.completeOAuthLogin("oauth-tok");
    // Reset only in-memory auth state while keeping token + profile cache in storage
    authActions.signOut();
    setStoredAccessToken("cached-jwt");
    // Re-populate cached profile via setCachedProfile simulation
    window.localStorage.setItem(
      "twiggy_genie_profile_cache",
      JSON.stringify({
        id: "u-1",
        email: "a@b.com",
        full_name: "Aarav",
        avatar_url: null,
        auth_provider: "google",
        is_eval_user: false,
        diet: "veg",
        allergens: [],
        city: "Bengaluru",
        default_budget: 500,
        addresses: [],
      }),
    );

    const ok = await authActions.bootstrap();
    expect(ok).toBe(true);
    expect(authActions.getSnapshot().status).toBe("authenticated");
    expect(authActions.getSnapshot().profile?.city).toBe("Bengaluru");
  });
});
