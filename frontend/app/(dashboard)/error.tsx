"use client";

import { ErrorPanel } from "@/components/ui/ErrorPanel";

// Inside the dashboard layout, so the sidebar stays and the owner can navigate away.
export default function DashboardError(props: { error: Error & { digest?: string }; reset: () => void }) {
  return <ErrorPanel {...props} />;
}
