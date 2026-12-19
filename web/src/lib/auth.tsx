import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, setUnauthorizedHandler, tokenStore } from "./api";
import type { AuthResponse, Me, StaffProperty } from "./types";

type AuthState = {
  me: Me | null;
  loading: boolean;
  signIn: (response: AuthResponse) => void;
  signOut: () => Promise<void>;
  refresh: () => Promise<unknown>;
  /** Резиденція, з якою зараз працює персонал. */
  staffProperty: StaffProperty | null;
  setStaffPropertyId: (id: number) => void;
};

const AuthContext = createContext<AuthState | null>(null);
const STAFF_KEY = "gurtom.staffProperty";

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [hasToken, setHasToken] = useState(() => Boolean(tokenStore.get()));
  const [staffPropertyId, setStaffPropertyIdState] = useState<number | null>(() => {
    const saved = localStorage.getItem(STAFF_KEY);
    return saved ? Number(saved) : null;
  });

  const meQuery = useQuery({
    queryKey: ["me"],
    queryFn: () => api.get<Me>("/api/me"),
    enabled: hasToken,
    staleTime: 60_000,
    retry: false,
  });

  const reset = useCallback(() => {
    tokenStore.clear();
    setHasToken(false);
    queryClient.clear();
  }, [queryClient]);

  useEffect(() => {
    setUnauthorizedHandler(reset);
  }, [reset]);

  const signIn = useCallback(
    (response: AuthResponse) => {
      queryClient.clear();
      tokenStore.set(response.access_token);
      queryClient.setQueryData(["me"], response.me);
      setHasToken(true);
    },
    [queryClient],
  );

  const signOut = useCallback(async () => {
    try {
      await api.post("/api/auth/logout");
    } catch {
      /* сесія вже недійсна */
    }
    reset();
  }, [reset]);

  const me = hasToken ? meQuery.data ?? null : null;
  const staffProperties = me?.staff_properties ?? [];
  const staffProperty =
    staffProperties.find((p) => p.property_id === staffPropertyId) ?? staffProperties[0] ?? null;

  const setStaffPropertyId = useCallback((id: number) => {
    localStorage.setItem(STAFF_KEY, String(id));
    setStaffPropertyIdState(id);
  }, []);

  const value = useMemo<AuthState>(
    () => ({
      me,
      loading: hasToken && meQuery.isPending,
      signIn,
      signOut,
      refresh: () => meQuery.refetch(),
      staffProperty,
      setStaffPropertyId,
    }),
    [me, hasToken, meQuery, signIn, signOut, staffProperty, setStaffPropertyId],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth outside AuthProvider");
  return ctx;
}

/** Куди вести користувача після входу. */
export function homePath(me: Me | null) {
  if (!me) return "/login";
  if (me.residency) return "/home";
  if (me.staff_properties.length) return "/staff";
  return "/home";
}
