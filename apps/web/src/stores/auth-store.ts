import { useSyncExternalStore } from "react";

import { authApi, registerUnauthorizedHandler, usersApi } from "@/lib/api-client";
import {
  clearStoredAccessToken,
  getStoredAccessToken,
  setStoredAccessToken,
} from "@/lib/auth";
import type {
  UserAddressCreatePayload,
  UserProfileResponse,
  UserProfileUpdatePayload,
} from "@/types/api";

export type AuthStatus = "idle" | "loading" | "authenticated" | "unauthenticated";

export interface AuthState {
  status: AuthStatus;
  profile: UserProfileResponse | null;
  error: string | null;
}

let state: AuthState = {
  status: "idle",
  profile: null,
  error: null,
};

const listeners = new Set<() => void>();

function emit(): void {
  for (const listener of listeners) {
    listener();
  }
}

function setState(patch: Partial<AuthState>): void {
  state = { ...state, ...patch };
  emit();
}

registerUnauthorizedHandler(() => {
  setState({ status: "unauthenticated", profile: null, error: null });
});

export const authActions = {
  getSnapshot(): AuthState {
    return state;
  },

  subscribe(listener: () => void): () => void {
    listeners.add(listener);
    return () => listeners.delete(listener);
  },

  async bootstrap(): Promise<boolean> {
    const token = getStoredAccessToken();
    if (!token) {
      setState({ status: "unauthenticated", profile: null, error: null });
      return false;
    }

    if (state.status === "authenticated" && state.profile) {
      return true;
    }

    setState({ status: "loading", error: null });
    try {
      const profile = await usersApi.getProfile();
      setState({ status: "authenticated", profile, error: null });
      return true;
    } catch (err) {
      const errStatus = (err as { status?: number })?.status;
      if (errStatus === 401 || errStatus === 403) {
        clearStoredAccessToken();
      }
      setState({
        status: "unauthenticated",
        profile: null,
        error: err instanceof Error ? err.message : "Session expired",
      });
      return false;
    }
  },

  async completeOAuthLogin(token: string): Promise<void> {
    setState({ status: "loading", error: null });
    try {
      const session = await authApi.syncSession(token);
      setStoredAccessToken(session.session_token || token);
      const profile = await usersApi.getProfile();
      setState({ status: "authenticated", profile, error: null });
    } catch (err) {
      clearStoredAccessToken();
      setState({
        status: "unauthenticated",
        profile: null,
        error: err instanceof Error ? err.message : "Sign in failed",
      });
      throw err;
    }
  },

  async refreshProfile(): Promise<void> {
    const profile = await usersApi.getProfile();
    setState({ status: "authenticated", profile, error: null });
  },

  async updateProfile(payload: UserProfileUpdatePayload): Promise<UserProfileResponse> {
    const updated = await usersApi.updateProfile(payload);
    setState({ profile: updated, error: null });
    return updated;
  },

  async addAddress(payload: UserAddressCreatePayload): Promise<void> {
    await usersApi.createAddress(payload);
    await authActions.refreshProfile();
  },

  async updateAddress(id: string, payload: Partial<UserAddressCreatePayload>): Promise<void> {
    await usersApi.updateAddress(id, payload);
    await authActions.refreshProfile();
  },

  async removeAddress(id: string): Promise<void> {
    await usersApi.deleteAddress(id);
    await authActions.refreshProfile();
  },

  signOut(): void {
    clearStoredAccessToken();
    setState({ status: "unauthenticated", profile: null, error: null });
  },

  resetForTest(): void {
    state = { status: "idle", profile: null, error: null };
    emit();
  },
};

export function useAuthStore(): AuthState {
  return useSyncExternalStore(
    authActions.subscribe,
    authActions.getSnapshot,
    authActions.getSnapshot,
  );
}
