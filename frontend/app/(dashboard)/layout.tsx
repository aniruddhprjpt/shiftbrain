import { Sidebar } from "@/components/layout/Sidebar";
import { logoutAction } from "./actions";
import { requireUser } from "@/lib/session";

export default async function DashboardLayout({ children }: { children: React.ReactNode }) {
  const me = await requireUser();
  return (
    <div className="min-h-screen">
      <Sidebar business={me.business} />
      <main className="mx-auto max-w-5xl px-4 py-8 md:ml-60 md:px-10 md:py-10">{children}</main>
      <form action={logoutAction} className="pb-8 text-center md:hidden">
        <button className="text-sm text-ink-muted">Log out</button>
      </form>
    </div>
  );
}
