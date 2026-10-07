import Link from "next/link";
import { GenerateButton } from "@/components/calendar/GenerateButton";
import { WeekGrid } from "@/components/calendar/WeekGrid";
import { ConfirmButton } from "@/components/staff/ConfirmButton";
import { ButtonLink } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { HeatLegend } from "@/components/demand/DemandHeatmap";
import { StaffingTips } from "@/components/demand/StaffingTips";
import { SickCoverPanel } from "@/components/calendar/SickCoverPanel";
import { GettingStarted } from "@/components/layout/GettingStarted";
import { buttonClass } from "@/components/ui/Button";
import { getAvailabilityOverview, getDemandWeek, getOnboarding, getScheduleWeek, listCallouts, type Schedule } from "@/lib/api";
import { requireUser } from "@/lib/session";
import { staffColor } from "@/lib/colors";
import { addDays, formatDayMonth, formatDayShort, gbp } from "@/lib/format";
import { publishAction } from "./actions";

export const metadata = { title: "Rota" };

export default async function SchedulePage({ searchParams }: { searchParams: { week?: string; sent?: string; missed?: string } }) {
  const data = await getScheduleWeek(searchParams.week);
  const week = data.week_start;
  const [overview, demand, allCallouts, onboarding, me] = await Promise.all([
    getAvailabilityOverview(week),
    getDemandWeek(week),
    listCallouts(),
    getOnboarding(),
    requireUser(),
  ]);
  const canPrint = me.business.access.features.includes("pdf");
  // Live sick calls show on every week (they're urgent); recently covered ones only on their own week.
  const callouts = allCallouts.filter((c) => c.status !== "covered" || c.shift.week_start === week);
  const levels = demand.enabled ? Object.fromEntries(demand.hours.map((h) => [`${h.date}|${h.hour}`, h.level])) : undefined;
  const { schedule } = data;
  const roles = Array.from(new Set(overview.staff.flatMap((s) => s.role_tags))).sort();
  const noReply = overview.staff.filter((s) => s.source === "none").length;

  return (
    <div className="space-y-6">
      <header className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <h1 className="text-2xl font-semibold tracking-tight">Rota</h1>
          <nav aria-label="Week" className="flex items-center gap-1">
            <Link href={`/schedule?week=${addDays(week, -7)}`} aria-label="Previous week" className="rounded-btn px-2.5 py-1.5 text-ink-muted transition-colors hover:bg-white hover:text-ink">
              ←
            </Link>
            <span className="min-w-[8.5rem] text-center font-medium">
              {formatDayMonth(week)} – {formatDayMonth(addDays(week, 6))}
            </span>
            <Link href={`/schedule?week=${addDays(week, 7)}`} aria-label="Next week" className="rounded-btn px-2.5 py-1.5 text-ink-muted transition-colors hover:bg-white hover:text-ink">
              →
            </Link>
          </nav>
          {schedule && <StatusBadge status={schedule.status} />}
        </div>
        {schedule && (
          <div className="flex items-start gap-2">
            {canPrint ? (
              <a href={`/print/rota?week=${week}&auto=1`} target="_blank" rel="noopener" className={buttonClass("ghost")}>
                Print / PDF
              </a>
            ) : (
              <Link href="/settings/billing" className={buttonClass("ghost")} title="Printing and PDF rotas are part of Pro">
                Print / PDF <span className="rounded bg-accent-soft px-1.5 text-xs text-accent">Pro</span>
              </Link>
            )}
            {schedule.status === "draft" && <GenerateButton week={week} regenerate />}
            {schedule.status === "draft" && (
              <form action={publishAction.bind(null, schedule.id, week)}>
                <ConfirmButton
                  variant="primary"
                  message={
                    schedule.totals.unfilled
                      ? `${schedule.totals.unfilled} shift${schedule.totals.unfilled === 1 ? " has" : "s have"} nobody yet. Publish anyway?`
                      : "Publish this rota? Everyone on it gets one message with their shifts."
                  }
                >
                  Publish
                </ConfirmButton>
              </form>
            )}
          </div>
        )}
      </header>

      <GettingStarted progress={onboarding} week={week} />

      <SickCoverPanel callouts={callouts} />

      {searchParams.sent !== undefined && schedule?.status === "published" && (
        <div role="status" className="card border-l-4 border-success px-5 py-4">
          <p className="font-medium">Rota published.</p>
          <p className="mt-0.5 text-sm text-ink-muted">
            {Number(searchParams.sent) > 0
              ? `${searchParams.sent} ${searchParams.sent === "1" ? "person has" : "people have"} been sent their shifts. `
              : Number(searchParams.missed) > 0
                ? ""
                : "Nobody new needed a message. "}
            Changes you make now are sent automatically to whoever they affect.{" "}
            <Link href="/settings#messages" className="text-accent hover:underline">
              See messages
            </Link>
          </p>
          {Number(searchParams.missed) > 0 && (
            <p className="mt-2 text-sm text-[#B45309]">
              {searchParams.missed} {searchParams.missed === "1" ? "person wasn't" : "people weren't"} sent their shifts because we have no way to reach them
              {me.business.access.features.includes("sms") ? "" : " — your plan sends rotas by email, and they have no email address"}.{" "}
              <Link href="/staff" className="underline">
                Add their details or copy their personal links
              </Link>
              .
            </p>
          )}
        </div>
      )}

      {!data.has_templates ? (
        <EmptyState
          title="First, tell us your usual shifts"
          body="When are you open and who do you need? Set up one day and copy it — takes about two minutes."
          action={<ButtonLink href="/schedule/setup">Set up shifts</ButtonLink>}
        />
      ) : overview.staff.length === 0 ? (
        <EmptyState title="Add your team" body="ShiftBrain needs people to put on the rota." action={<ButtonLink href="/staff/new">Add team member</ButtonLink>} />
      ) : !schedule ? (
        <div className="card flex flex-col items-center px-6 py-14 text-center">
          <h2 className="text-xl font-semibold">Build this week&apos;s rota in one click</h2>
          <p className="mt-2 max-w-md text-[15px] text-ink-muted">
            ShiftBrain matches your shifts to people&apos;s availability and roles, keeps everyone within legal hours and rest breaks, and shares the hours out
            fairly.
          </p>
          <p className="mt-4 text-sm text-ink-muted">
            {overview.staff.length - noReply} of {overview.staff.length} have sent availability
            {noReply > 0 && (
              <>
                {" · "}
                <Link href={`/availability?week=${week}`} className="text-accent hover:underline">
                  see who&apos;s missing
                </Link>
              </>
            )}
          </p>
          <div className="mt-8">
            <GenerateButton week={week} large />
          </div>
        </div>
      ) : (
        <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_18rem]">
          <div className="min-w-0 space-y-3">
            <WeekGrid schedule={schedule} roles={roles} levels={levels} />
            {levels && <HeatLegend />}
          </div>
          <aside className="space-y-6">
            <Alerts schedule={schedule} noReply={noReply} week={week} />
            <section className="card p-5" aria-labelledby="busy-heading">
              <h2 id="busy-heading" className="font-semibold">
                Busy times
              </h2>
              {demand.enabled ? (
                <div className="mt-3 space-y-3">
                  <StaffingTips tips={demand.recommendations} limit={3} />
                  <Link href={`/demand?week=${week}`} className="block text-sm text-accent hover:underline">
                    See the forecast →
                  </Link>
                </div>
              ) : demand.locked ? (
                <p className="mt-2 text-sm text-ink-muted">
                  Predict busy times from your sales.{" "}
                  <Link href="/settings/billing" className="text-accent hover:underline">
                    Part of Pro
                  </Link>
                </p>
              ) : (
                <p className="mt-2 text-sm text-ink-muted">
                  <Link href="/demand" className="text-accent hover:underline">
                    Upload past sales
                  </Link>{" "}
                  to see when you&apos;ll be busy and where the rota is thin.
                </p>
              )}
            </section>
            <CostSummary schedule={schedule} />
            <Link href="/schedule/setup" className="block text-sm text-ink-muted transition-colors hover:text-ink">
              Edit usual shifts →
            </Link>
          </aside>
        </div>
      )}
    </div>
  );
}

function StatusBadge({ status }: { status: Schedule["status"] }) {
  return status === "published" ? (
    <span className="rounded-full bg-success-soft px-2.5 py-1 text-xs font-medium text-[#15803D]">Published</span>
  ) : (
    <span className="rounded-full bg-line px-2.5 py-1 text-xs font-medium text-ink-muted">Draft</span>
  );
}

function Alerts({ schedule, noReply, week }: { schedule: Schedule; noReply: number; week: string }) {
  const flagged = schedule.shifts.filter((s) => s.staff_id !== null && s.warnings.length > 0);
  // One line per problem: a weekly-limit breach is about the person (no day), and a rest/clash
  // breach shows up on both shifts involved — de-duplicating the text collapses both.
  const issueList = Array.from(
    new Set(
      flagged.flatMap((s) =>
        s.warnings.map((w) => `${w.includes("weekly limit") ? "" : `${formatDayShort(s.date)} · `}${s.staff_name?.split(" ")[0]}: ${w.toLowerCase()}`),
      ),
    ),
  );
  const { unfilled } = schedule.totals;
  const allGood = unfilled === 0 && flagged.length === 0 && noReply === 0;
  return (
    <section className="card p-5" aria-labelledby="alerts-heading">
      <h2 id="alerts-heading" className="font-semibold">
        Alerts
      </h2>
      {allGood ? (
        <p className="mt-2 text-sm text-[#15803D]">✓ Every shift is filled and every rule is met.</p>
      ) : (
        <ul className="mt-3 space-y-3 text-sm">
          {unfilled > 0 && (
            <li className="flex gap-2">
              <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-danger" aria-hidden />
              <span>
                <strong>{unfilled}</strong> shift{unfilled === 1 ? "" : "s"} with nobody — click a red one to pick someone.
              </span>
            </li>
          )}
          {flagged.length > 0 && (
            <li className="flex gap-2">
              <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-warning" aria-hidden />
              <span>
                <strong>{flagged.length}</strong> shift{flagged.length === 1 ? " breaks" : "s break"} a rule:
                <ul className="mt-1 space-y-0.5 text-ink-muted">
                  {issueList.slice(0, 5).map((text) => (
                    <li key={text}>{text}</li>
                  ))}
                  {issueList.length > 5 && <li>…and {issueList.length - 5} more</li>}
                </ul>
              </span>
            </li>
          )}
          {noReply > 0 && (
            <li className="flex gap-2">
              <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-ink-faint" aria-hidden />
              <span>
                <Link href={`/availability?week=${week}`} className="hover:text-accent">
                  <strong>{noReply}</strong> {noReply === 1 ? "person hasn't" : "people haven't"} sent availability
                </Link>
              </span>
            </li>
          )}
        </ul>
      )}
    </section>
  );
}

function CostSummary({ schedule }: { schedule: Schedule }) {
  return (
    <section className="card p-5" aria-labelledby="cost-heading">
      <h2 id="cost-heading" className="font-semibold">
        This week
      </h2>
      <dl className="mt-3 grid grid-cols-2 gap-3">
        <div>
          <dt className="text-xs text-ink-muted">Wage cost</dt>
          <dd className="text-xl font-semibold tabular-nums">{gbp.format(Number(schedule.totals.cost))}</dd>
        </div>
        <div>
          <dt className="text-xs text-ink-muted">Hours</dt>
          <dd className="text-xl font-semibold tabular-nums">{schedule.totals.hours}</dd>
        </div>
      </dl>
      {schedule.staff_summary.length > 0 && (
        <ul className="mt-4 space-y-2 border-t border-line pt-4 text-sm">
          {schedule.staff_summary.map((s) => {
            const nearLimit = s.hours >= s.max_hours * 0.9;
            return (
              <li key={s.staff_id} className="flex items-center gap-2">
                <span className={`h-2.5 w-2.5 shrink-0 rounded-full ring-1 ${staffColor(s.staff_id)}`} aria-hidden />
                <span className="min-w-0 flex-1 truncate">{s.name}</span>
                <span className={`tabular-nums ${s.hours > s.max_hours ? "font-medium text-danger" : nearLimit ? "text-[#B45309]" : "text-ink-muted"}`}>
                  {s.hours}/{s.max_hours}h
                </span>
                <span className="w-16 text-right tabular-nums text-ink-muted">{gbp.format(Number(s.cost))}</span>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
