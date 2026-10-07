import Link from "next/link";
import { Sidebar } from "@/components/layout/Sidebar";
import { logoutAction } from "./actions";
import { requireUser } from "@/lib/session";

export default async function DashboardLayout({ children }: { children: React.ReactNode }) {
  const me = await requireUser();
  const { access } = me.business;
  return (
    <div className="min-h-screen">
      <Sidebar business={me.business} />
      <main className="mx-auto max-w-7xl px-4 py-8 md:ml-60 md:px-10 md:py-10">
        {!access.active && (
          <div role="alert" className="mb-8 flex flex-col gap-3 rounded-card border border-danger/20 bg-danger-soft px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-[15px]">
              <span className="font-medium">Your free trial has ended.</span> Everything is saved — choose a plan to build and publish rotas again.
            </p>
            <Link href="/settings/billing" className="shrink-0 rounded-btn bg-danger px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-danger/90">
              Choose a plan
            </Link>
          </div>
        )}
        {children}
      </main>
      <form action={logoutAction} className="pb-8 text-center md:hidden">
        <button className="text-sm text-ink-muted">Log out</button>
      </form>
    </div>
  );
}
