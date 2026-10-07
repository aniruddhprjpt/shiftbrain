import type { Metadata } from "next";
import { AvailabilityForm } from "@/components/staff/AvailabilityForm";
import { TimeOffSection } from "@/components/staff/TimeOffSection";
import { ApiError, getPortal, getPortalAvailability, listPortalShifts, listPortalTimeOff } from "@/lib/api";
import { formatDayFull, formatTime } from "@/lib/format";
import { saveAvailabilityAction } from "./actions";

export const metadata: Metadata = { title: "Your availability", robots: { index: false, follow: false } };

export default async function StaffPortalPage({ params, searchParams }: { params: { token: string }; searchParams: { week?: string } }) {
  let data;
  try {
    data = await Promise.all([
      getPortal(params.token),
      getPortalAvailability(params.token, searchParams.week),
      listPortalTimeOff(params.token),
      listPortalShifts(params.token),
    ]);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) {
      return <Message title="This link isn't working" body="It may have been replaced with a new one. Ask your manager to send you your latest link." />;
    }
    if (e instanceof ApiError && e.status === 429) {
      return <Message title="Too many tries" body="Please wait a minute, then refresh this page." />;
    }
    return <Message title="Couldn't load your page" body="Check your signal and refresh the page." />;
  }
  const [staff, week, timeOff, shifts] = data;
  const firstName = staff.name.split(" ")[0] ?? staff.name;

  return (
    <main className="mx-auto max-w-md px-4 pt-6">
      <p className="text-sm font-medium text-ink-muted">{staff.business_name}</p>
      <h1 className="mt-1 text-2xl font-semibold tracking-tight">Hi {firstName} 👋</h1>

      {shifts.length > 0 && (
        <section aria-labelledby="shifts-heading" className="mt-6">
          <h2 id="shifts-heading" className="text-lg font-semibold">
            Your next shifts
          </h2>
          <ul className="mt-3 space-y-2">
            {shifts.slice(0, 7).map((s) => (
              <li key={`${s.date}-${s.start_time}`} className="card flex items-center justify-between px-4 py-3">
                <span className="font-medium">{formatDayFull(s.date)}</span>
                <span className="text-[15px] tabular-nums text-ink-muted">
                  {formatTime(s.start_time)}–{formatTime(s.end_time)}
                  {s.role && <span className="capitalize"> · {s.role}</span>}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <h2 className="mb-6 mt-8 text-lg font-semibold">When can you work?</h2>
      {/* key: a different week is a fresh form */}
      <AvailabilityForm key={week.week_start} data={week} firstName={firstName} save={saveAvailabilityAction.bind(null, params.token)} />
      <TimeOffSection token={params.token} requests={timeOff} />
      {/* Bottom margin keeps the fixed save bar from covering content */}
      <p className="mb-48 mt-10 text-center text-xs text-ink-faint">This link is just for you — please don&apos;t share it.</p>
    </main>
  );
}

function Message({ title, body }: { title: string; body: string }) {
  return (
    <main className="mx-auto max-w-md px-4 py-16 text-center">
      <h1 className="text-xl font-semibold">{title}</h1>
      <p className="mt-2 text-[15px] text-ink-muted">{body}</p>
    </main>
  );
}
