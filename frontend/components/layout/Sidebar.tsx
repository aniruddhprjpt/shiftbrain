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

function trialDaysLeft(business: Business): number | null {
  if (business.subscription_tier !== "trial" || !business.trial_ends_at) return null;
  return Math.max(0, Math.ceil((new Date(business.trial_ends_at).getTime() - Date.now()) / 86_400_000));
}

export function Sidebar({ business }: { business: Business }) {
  const days = trialDaysLeft(business);
  return (
    <aside className="border-b border-line bg-white md:fixed md:inset-y-0 md:left-0 md:w-60 md:border-b-0 md:border-r">
      <div className="flex items-center justify-between gap-4 px-4 py-4 md:flex-col md:items-stretch md:px-5 md:py-6">
        <div>
          <Link href="/schedule" className="text-lg font-bold text-accent">
            ShiftBrain
          </Link>
          <p className="truncate text-sm text-ink-muted">{business.name}</p>
        </div>
        <nav className="flex gap-1 md:mt-6 md:flex-col">
          {NAV.map((item) => (
            <Link key={item.href} href={item.href} className="rounded-btn px-3 py-2 text-[15px] font-medium text-ink transition-colors hover:bg-canvas">
              {item.label}
            </Link>
          ))}
        </nav>
      </div>
      <div className="hidden px-5 md:absolute md:inset-x-0 md:bottom-6 md:block">
        {days !== null && (
          <p className="mb-3 rounded-btn bg-accent-soft px-3 py-2 text-sm text-accent">
            {days === 0 ? "Trial ends today" : `${days} day${days === 1 ? "" : "s"} left in trial`}
          </p>
        )}
        <form action={logoutAction}>
          <button className="text-sm text-ink-muted transition-colors hover:text-ink">Log out</button>
        </form>
      </div>
    </aside>
  );
}
