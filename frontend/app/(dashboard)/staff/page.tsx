import Link from "next/link";
import { ButtonLink } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { CopyLinkButton } from "@/components/staff/CopyLinkButton";
import { listStaff, type StaffMember } from "@/lib/api";
import { formatUkPhone, gbp } from "@/lib/format";

export const metadata = { title: "Team" };

export default async function StaffPage({ searchParams }: { searchParams: { inactive?: string; welcome?: string } }) {
  const showInactive = searchParams.inactive === "1";
  const staff = await listStaff({ includeInactive: showInactive });
  const activeCount = staff.filter((s) => s.is_active).length;

  return (
    <div className="space-y-8">
      {searchParams.welcome === "1" && (
        <div className="card border-l-4 border-accent p-5">
          <p className="font-semibold">You&apos;re in. Let&apos;s add your team.</p>
          <p className="mt-1 text-[15px] text-ink-muted">
            Add everyone who works shifts. Each person gets a private link to send their availability — no app, no password.
          </p>
        </div>
      )}

      <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Team</h1>
          <p className="mt-1 text-[15px] text-ink-muted">
            {activeCount} {activeCount === 1 ? "person" : "people"} on the rota
          </p>
        </div>
        <ButtonLink href="/staff/new">Add team member</ButtonLink>
      </header>

      {staff.length === 0 ? (
        <EmptyState
          title={showInactive ? "No one here yet" : "Your team lives here"}
          body="Add the people who work shifts. You'll get a link for each of them to share their availability."
          action={<ButtonLink href="/staff/new">Add your first team member</ButtonLink>}
        />
      ) : (
        <ul className="space-y-3">
          {staff.map((s) => (
            <StaffRow key={s.id} staff={s} />
          ))}
        </ul>
      )}

      <p className="text-center text-sm">
        <Link href={showInactive ? "/staff" : "/staff?inactive=1"} className="text-ink-muted transition-colors hover:text-ink">
          {showInactive ? "Hide former staff" : "Show former staff"}
        </Link>
      </p>
    </div>
  );
}

function StaffRow({ staff }: { staff: StaffMember }) {
  const initials = staff.name.split(" ").map((p) => p[0]).slice(0, 2).join("").toUpperCase();
  return (
    <li className={`card flex flex-col gap-4 p-5 sm:flex-row sm:items-center ${staff.is_active ? "" : "opacity-60"}`}>
      <div className="flex min-w-0 flex-1 items-center gap-4">
        <span aria-hidden className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-accent-soft font-semibold text-accent">
          {initials}
        </span>
        <div className="min-w-0">
          <Link href={`/staff/${staff.id}`} className="font-medium transition-colors hover:text-accent">
            {staff.name}
          </Link>
          {!staff.is_active && <span className="ml-2 rounded-full bg-line px-2 py-0.5 text-xs text-ink-muted">Former</span>}
          {staff.sms_opt_out && (
            <span className="ml-2 rounded-full bg-warning-soft px-2 py-0.5 text-xs text-[#B45309]" title="They texted STOP. We'll email them if we have an address; they can text START to turn texts back on.">
              Texts off
            </span>
          )}
          <p className="truncate text-sm text-ink-muted">
            {[staff.phone && formatUkPhone(staff.phone), `${gbp.format(Number(staff.hourly_rate))}/hr`, `max ${staff.max_hours_week}h`]
              .filter(Boolean)
              .join(" · ")}
          </p>
          {staff.role_tags.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {staff.role_tags.map((tag) => (
                <span key={tag} className="rounded-full bg-canvas px-2.5 py-0.5 text-xs font-medium capitalize text-ink-muted ring-1 ring-line">
                  {tag}
                </span>
              ))}
            </div>
          )}
        </div>
      </div>
      <div className="flex gap-2">
        {staff.is_active && <CopyLinkButton link={staff.magic_link} />}
        <ButtonLink href={`/staff/${staff.id}`} variant="ghost">
          Edit
        </ButtonLink>
      </div>
    </li>
  );
}
