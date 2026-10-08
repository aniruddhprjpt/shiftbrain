import Link from "next/link";
import type { Business } from "@/lib/api";
import { logoutAction } from "@/app/(dashboard)/actions";

const NAV = [
  { href: "/schedule", label: "Rota" },
  { href: "/availability", label: "Availability" },
  { href: "/demand", label: "Busy times" },
  { href: "/staff", label: "Team" },
  { href: "/settings", label: "Settings" },
];

function PlanBadge({ business }: { business: Business }) {
  const a = business.access;
  if (a.early_access) {
    return (
      <Link href="/settings/billing" className="mb-3 block rounded-btn bg-accent-soft px-3 py-2 text-sm text-accent transition-colors hover:bg-accent/15">
        Early access · <span className="font-medium">free</span>
      </Link>
    );
  }
  if (a.is_trial) {
    const d = a.days_left_in_trial ?? 0;
    return (
      <Link href="/settings/billing" className="mb-3 block rounded-btn bg-accent-soft px-3 py-2 text-sm text-accent transition-colors hover:bg-accent/15">
        {d === 0 ? "Trial ends today" : `${d} day${d === 1 ? "" : "s"} left in trial`} · <span className="font-medium">Choose plan</span>
      </Link>
    );
  }
  if (!a.active) {
    return (
      <Link href="/settings/billing" className="mb-3 block rounded-btn bg-danger-soft px-3 py-2 text-sm font-medium text-danger">
        Trial ended — choose a plan
      </Link>
    );
  }
  return (
    <Link href="/settings/billing" className="mb-3 block text-sm text-ink-muted hover:text-ink">
      {a.plan_name} plan
    </Link>
  );
}

export function Sidebar({ business }: { business: Business }) {
  return (
    <aside className="border-b border-line bg-white md:fixed md:inset-y-0 md:left-0 md:w-60 md:border-b-0 md:border-r">
      <div className="flex flex-col gap-3 px-4 py-4 md:items-stretch md:px-5 md:py-6">
        <div>
          <Link href="/schedule" className="text-lg font-bold text-accent">
            ShiftBrain
          </Link>
          <p className="truncate text-sm text-ink-muted">{business.name}</p>
        </div>
        <nav className="-mx-4 flex gap-1 overflow-x-auto px-4 [scrollbar-width:none] md:mx-0 md:mt-3 md:flex-col md:px-0">
          {NAV.map((item) => (
            <Link key={item.href} href={item.href} className="shrink-0 rounded-btn px-3 py-2 text-[15px] font-medium text-ink transition-colors hover:bg-canvas">
              {item.label}
            </Link>
          ))}
        </nav>
      </div>
      <div className="hidden px-5 md:absolute md:inset-x-0 md:bottom-6 md:block">
        <PlanBadge business={business} />
        <form action={logoutAction}>
          <button className="text-sm text-ink-muted transition-colors hover:text-ink">Log out</button>
        </form>
      </div>
    </aside>
  );
}
