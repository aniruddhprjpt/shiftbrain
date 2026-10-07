import Link from "next/link";
import { PrintButton } from "@/components/calendar/PrintButton";
import { getScheduleWeek, type ScheduleShift } from "@/lib/api";
import { addDays, formatDayMonth, formatDayShort, formatTime } from "@/lib/format";
import { requireUser } from "@/lib/session";

export const metadata = { title: "Print rota" };

/** The rota as it goes on the staff-room wall: one row per person, A4 landscape. */
export default async function PrintRotaPage({ searchParams }: { searchParams: { week?: string; auto?: string } }) {
  const me = await requireUser();
  if (!me.business.access.features.includes("pdf")) {
    return (
      <Notice
        title="Printing rotas is part of Pro"
        body="Upgrade to print the rota or save it as a PDF."
        href="/settings/billing"
        cta="See plans"
      />
    );
  }
  const data = await getScheduleWeek(searchParams.week);
  const schedule = data.schedule;
  if (!schedule) {
    return <Notice title="No rota for this week yet" body="Build it first, then print." href={`/schedule?week=${data.week_start}`} cta="Back to the rota" />;
  }

  const days = Array.from({ length: 7 }, (_, i) => addDays(schedule.week_start, i));
  const byPerson = new Map<string, { name: string; shifts: ScheduleShift[]; hours: number }>();
  for (const s of schedule.shifts) {
    const key = s.staff_id === null ? "~unfilled" : `${s.staff_name}|${s.staff_id}`;
    const row = byPerson.get(key) ?? { name: s.staff_name ?? "Not yet filled", shifts: [], hours: 0 };
    row.shifts.push(s);
    row.hours += s.hours;
    byPerson.set(key, row);
  }
  // People alphabetically, unfilled shifts last.
  const rows = Array.from(byPerson.entries())
    .sort(([a], [b]) => (a === "~unfilled" ? 1 : b === "~unfilled" ? -1 : a.localeCompare(b)))
    .map(([, r]) => r);
  const printedOn = new Intl.DateTimeFormat("en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: me.business.timezone }).format(new Date());

  return (
    <main className="mx-auto max-w-[1100px] bg-white p-8 text-ink print:max-w-none print:p-0">
      <style>{`@page { size: A4 landscape; margin: 12mm; } @media print { body { background: white; } }`}</style>
      <div className="mb-6 flex items-center justify-between gap-4 print:hidden">
        <Link href={`/schedule?week=${schedule.week_start}`} className="text-sm text-ink-muted hover:text-ink">
          ← Back to the rota
        </Link>
        <PrintButton auto={searchParams.auto === "1"} />
      </div>

      <header className="mb-4 flex items-end justify-between border-b-2 border-ink pb-3">
        <div>
          <p className="text-sm text-ink-muted">{me.business.name}</p>
          <h1 className="text-2xl font-bold">
            Rota · {formatDayMonth(schedule.week_start)} – {formatDayMonth(addDays(schedule.week_start, 6))}
          </h1>
        </div>
        <p className="text-sm text-ink-muted">{schedule.status === "published" ? "Published" : "DRAFT — may change"}</p>
      </header>

      <table className="w-full table-fixed border-collapse text-[12px]">
        <thead>
          <tr>
            <th scope="col" className="w-32 border border-ink/30 bg-canvas p-2 text-left">
              Name
            </th>
            {days.map((d) => (
              <th key={d} scope="col" className="border border-ink/30 bg-canvas p-2 text-center">
                {formatDayShort(d)}
              </th>
            ))}
            <th scope="col" className="w-14 border border-ink/30 bg-canvas p-2 text-right">
              Hours
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.name} className="break-inside-avoid">
              <th scope="row" className={`border border-ink/30 p-2 text-left ${r.name === "Not yet filled" ? "italic text-ink-muted" : "font-semibold"}`}>
                {r.name}
              </th>
              {days.map((d) => (
                <td key={d} className="border border-ink/30 p-1.5 align-top">
                  {r.shifts
                    .filter((s) => s.date === d)
                    .map((s) => (
                      <div key={s.id} className="leading-tight">
                        <span className="font-medium tabular-nums">
                          {formatTime(s.start_time)}–{formatTime(s.end_time)}
                        </span>
                        {s.role_required && <span className="block capitalize text-ink-muted">{s.role_required}</span>}
                      </div>
                    ))}
                </td>
              ))}
              <td className="border border-ink/30 p-2 text-right tabular-nums">{Math.round(r.hours * 10) / 10}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-4 text-xs text-ink-muted">
        Printed {printedOn}. Check your personal ShiftBrain link for the latest version.
      </p>
    </main>
  );
}

function Notice({ title, body, href, cta }: { title: string; body: string; href: string; cta: string }) {
  return (
    <main className="mx-auto max-w-md px-4 py-20 text-center">
      <h1 className="text-xl font-semibold">{title}</h1>
      <p className="mt-2 text-ink-muted">{body}</p>
      <Link href={href} className="mt-6 inline-block rounded-btn bg-accent px-4 py-2 text-sm font-medium text-white">
        {cta}
      </Link>
    </main>
  );
}
