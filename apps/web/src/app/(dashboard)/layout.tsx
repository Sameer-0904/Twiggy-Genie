import type { ReactNode } from "react";

import { AppShell } from "@/components/shared/app-shell";
import { AuthGuard } from "@/components/shared/auth-guard";

export default function DashboardLayout({ children }: { children: ReactNode }) {
  return (
    <AuthGuard>
      <AppShell>{children}</AppShell>
    </AuthGuard>
  );
}
