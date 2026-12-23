import { AUTH_TOKEN_STORAGE_KEY } from "@/config/constants";

export function getStoredAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(AUTH_TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredAccessToken(token: string): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, token);
  } catch {
    // Ignore storage quota / privacy mode failures cleanly
  }
}

export function clearStoredAccessToken(): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(AUTH_TOKEN_STORAGE_KEY);
  } catch {
    // Ignore storage failures cleanly
  }
}

export interface ParsedOAuthCallback {
  accessToken: string | null;
  error: string | null;
}

export function parseOAuthCallbackUrl(
  hash: string,
  search: string,
): ParsedOAuthCallback {
  const hashParams = new URLSearchParams(hash.startsWith("#") ? hash.slice(1) : hash);
  const queryParams = new URLSearchParams(search.startsWith("?") ? search.slice(1) : search);

  const error =
    queryParams.get("error_description") ||
    queryParams.get("error") ||
    hashParams.get("error_description") ||
    hashParams.get("error");

  if (error) {
    return { accessToken: null, error };
  }

  const accessToken = hashParams.get("access_token") || queryParams.get("access_token");
  return { accessToken, error: null };
}
