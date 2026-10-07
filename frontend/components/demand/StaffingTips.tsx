import type { StaffingTip } from "@/lib/api";
import { formatDayShort, formatHour } from "@/lib/format";

/** "Fri 16 · 6pm–9pm: busy — needs about 5, rota has 3" */
const has = (t: StaffingTip) => (t.source === "rota" ? `rota has ${t.scheduled}` : `usual shifts have ${t.scheduled}`);

export function StaffingTips({ tips, limit }: { tips: StaffingTip[]; limit?: number }) {
  const shown = limit ? tips.slice(0, limit) : tips;
  if (tips.length === 0) {
    return <p className="text-sm text-[#15803D]">✓ Your staffing matches the predicted busy times.</p>;
  }
  return (
    <ul className="space-y-2.5 text-sm">
      {shown.map((t) => (
        <li key={`${t.date}-${t.start_hour}`} className="flex gap-2">
          <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${t.kind === "under" ? "bg-danger" : "bg-success"}`} aria-hidden />
          <span>
            <span className="font-medium">
              {formatDayShort(t.date)} · {formatHour(t.start_hour)}–{formatHour(t.end_hour)}
            </span>
            {t.kind === "under" ? <> is busy: needs about {t.needed}, {has(t)}.</> : <> is quiet: {t.needed} would do, {has(t)}.</>}
          </span>
        </li>
      ))}
      {limit && tips.length > limit && <li className="text-ink-muted">…and {tips.length - limit} more</li>}
    </ul>
  );
}
