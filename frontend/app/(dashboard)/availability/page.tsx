import Link from "next/link";
import { CopyLinkButton } from "@/components/staff/CopyLinkButton";
import { ConfirmButton } from "@/components/staff/ConfirmButton";
import { ButtonLink } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { getAvailabilityOverview, listTimeOff, type ResolvedDay, type StaffWeekAvailability, type TimeOffRequest } from "@/lib/api";
import { DAY_KEYS, dayStatus } from "@/lib/availability";
import { addDays, formatDateRange, formatDayMonth, formatDayShort, formatTime } from "@/lib/format";
import { decideTimeOffAction } from "../actions";

export const metadata = { title: "Availability" };

export default async function AvailabilityPage({ searchParams }: { searchParams: { week?: string } }) {
  const [overview, pending] = await Promise.all([getAvailabilityOverview(searchParams.week), listTimeOff("pending")]);
  const week = overview.week_start;
  const replied = overview.staff.filter((s) => s.source === "week").length;
  const usual = overview.staff.filter((s) => s.source === "pattern").length;

  return (
    <div className="space-y-8">
      <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Availability</h1>
          <p className="mt-1 text-[15px] text-ink-muted">
            {overview.staff.length === 0
              ? "Nobody on the team yet"
              : `${replied} of ${overview.staff.length} replied for this week${usual ? ` · ${usual} on their usual week` : ""}`}
          </p>
        </div>
        <nav aria-label="Week" className="flex items-center gap-1">
          <Link href={`/availability?week=${addDays(week, -7)}`} className="rounded-btn px-3 py-2 text-ink-muted transition-colors hover:bg-white hover:text-ink" aria-label="Previous week">
            ←
          </Link>
          <span className="min-w-[9rem] text-center font-medium">
            {formatDayMonth(week)} – {formatDayMonth(addDays(week, 6))}
          </span>
          <Link href={`/availability?week=${addDays(week, 7)}`} className="rounded-btn px-3 py-2 text-ink-muted transition-colors hover:bg-white hover:text-ink" aria-label="Next week">
            →
          </Link>
        </nav>
      </header>

      {pending.length > 0 && <PendingTimeOff requests={pending} />}

      {overview.staff.length === 0 ? (
        <EmptyState
          title="Add your team first"
          body="Once people are on the team, you'll see who can work which days right here."
          action={<ButtonLink href="/staff/new">Add team member</ButtonLink>}
        />
      ) : (
        <>
          <Legend />
          <div className="card overflow-x-auto">
            <table className="w-full min-w-[760px] border-collapse text-sm">
              <thead>
                <tr className="border-b border-line text-left text-ink-muted">
                  <th scope="col" className="sticky left-0 z-[1] w-48 bg-white px-4 py-3 font-medium">
                    Team member
                  </th>
                  {DAY_KEYS.map((k, i) => (
                    <th key={k} scope="col" className="px-1.5 py-3 text-center font-medium">
                      {formatDayShort(addDays(week, i))}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {overview.staff.map((s) => (
                  <StaffRow key={s.id} staff={s} week={week} />
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}

function StaffRow({ staff, week }: { staff: StaffWeekAvailability; week: string }) {
  const noReply = staff.source === "none";
  return (
    <tr className="border-b border-line last:border-0">
      <th scope="row" className="sticky left-0 z-[1] bg-white px-4 py-3 text-left font-normal">
        <Link href={`/availability/${staff.id}?week=${week}`} className="group flex items-baseline gap-2 font-medium transition-colors hover:text-accent">
          {staff.name}
          <span className="text-xs font-normal text-ink-faint transition-colors group-hover:text-accent">Edit</span>
        </Link>
        {noReply ? (
          <span className="text-xs text-ink-muted">
            No reply ·{" "}
            <CopyLinkButton link={staff.magic_link} label="copy their link" className="text-xs text-accent underline-offset-2 hover:underline" />
          </span>
        ) : staff.source === "pattern" ? (
          <span className="text-xs text-ink-muted">Usual week</span>
        ) : null}
        {staff.notes && (
          <span className="mt-0.5 block max-w-[11rem] truncate text-xs italic text-ink-muted" title={staff.notes}>
            “{staff.notes}”
          </span>
        )}
      </th>
      {DAY_KEYS.map((k) => (
        <td key={k} className="px-1 py-2">
          <Cell day={staff.days[k]} noReply={noReply} />
        </td>
      ))}
    </tr>
  );
}

function Cell({ day, noReply }: { day: ResolvedDay; noReply: boolean }) {
  const hours = day.start && day.end ? `${formatTime(day.start)}–${formatTime(day.end)}` : null;
  const base = "flex min-h-[52px] flex-col items-center justify-center rounded-input px-1 text-center text-xs leading-tight";

  if (day.time_off === "approved") return <div className={`${base} bg-accent-soft font-medium text-accent`}>Time off</div>;

  const pendingNote = day.time_off === "pending" ? <span className="mt-0.5 text-[10px] text-accent">off requested</span> : null;
  if (noReply) {
    return (
      <div className={`${base} border border-dashed border-line text-ink-faint`}>
        —{pendingNote}
      </div>
    );
  }
  const status = dayStatus(day);
  const style = {
    yes: "bg-success-soft text-[#15803D]",
    rather_not: "bg-warning-soft text-[#B45309]",
    no: "bg-danger-soft text-danger",
  }[status];
  const label = { yes: hours ?? "Any time", rather_not: "Rather not", no: "Can't" }[status];
  return (
    <div className={`${base} ${style}`}>
      <span className="font-medium">{label}</span>
      {status === "rather_not" && hours && <span className="mt-0.5">{hours}</span>}
      {pendingNote}
    </div>
  );
}

function Legend() {
  const items = [
    ["bg-success-soft", "Can work"],
    ["bg-warning-soft", "Rather not"],
    ["bg-danger-soft", "Can't"],
    ["bg-accent-soft", "Time off"],
    ["border border-dashed border-line", "No reply (assumed free)"],
  ] as const;
  return (
    <ul className="flex flex-wrap gap-x-5 gap-y-2 text-sm text-ink-muted">
      {items.map(([cls, label]) => (
        <li key={label} className="flex items-center gap-2">
          <span className={`h-3.5 w-3.5 rounded ${cls}`} aria-hidden />
          {label}
        </li>
      ))}
    </ul>
  );
}

function PendingTimeOff({ requests }: { requests: TimeOffRequest[] }) {
  return (
    <section className="card p-5" aria-labelledby="pending-heading">
      <h2 id="pending-heading" className="font-semibold">
        Time off to answer <span className="ml-1 rounded-full bg-warning-soft px-2 py-0.5 text-sm text-[#B45309]">{requests.length}</span>
      </h2>
      <ul className="mt-3 divide-y divide-line">
        {requests.map((r) => (
          <li key={r.id} className="flex flex-col gap-3 py-3 sm:flex-row sm:items-center">
            <div className="min-w-0 flex-1">
              <p>
                <span className="font-medium">{r.staff_name}</span> · {formatDateRange(r.start_date, r.end_date)}
              </p>
              <p className="truncate text-sm text-ink-muted">{r.reason}</p>
            </div>
            <div className="flex gap-2">
              <form action={decideTimeOffAction.bind(null, r.id, false)}>
                <ConfirmButton variant="secondary" message={`Decline ${r.staff_name}'s time off?`}>
                  Decline
                </ConfirmButton>
              </form>
              <form action={decideTimeOffAction.bind(null, r.id, true)}>
                <ConfirmButton variant="primary">Approve</ConfirmButton>
              </form>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
