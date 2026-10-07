import type { DemandWeek } from "@/lib/api";
import { heat } from "@/lib/colors";
import { addDays, formatDayShort, formatHour } from "@/lib/format";

/** Hours down, days across; colour = predicted busyness. */
export function DemandHeatmap({ week }: { week: DemandWeek }) {
  const days = Array.from({ length: 7 }, (_, i) => addDays(week.week_start, i));
  const hours = Array.from(new Set(week.hours.map((h) => h.hour))).sort((a, b) => a - b);
  const byKey = new Map(week.hours.map((h) => [`${h.date}|${h.hour}`, h]));
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[560px] table-fixed border-separate border-spacing-1 text-xs">
        <thead>
          <tr className="text-ink-muted">
            <th scope="col" className="w-14" />
            {days.map((d) => (
              <th key={d} scope="col" className="pb-1 font-medium">
                {formatDayShort(d)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {hours.map((hour) => (
            <tr key={hour}>
              <th scope="row" className="pr-2 text-right font-normal tabular-nums text-ink-muted">
                {formatHour(hour)}
              </th>
              {days.map((d) => {
                const cell = byKey.get(`${d}|${hour}`);
                return (
                  <td
                    key={d}
                    className="h-7 rounded-[4px] text-center tabular-nums text-ink/70"
                    style={cell ? { background: heat(cell.level, 0.55) } : undefined}
                    title={cell ? `${formatDayShort(d)} ${formatHour(hour)}: ~${cell.demand}` : "Closed"}
                  >
                    {cell ? Math.round(cell.demand) : ""}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function HeatLegend() {
  return (
    <div className="flex items-center gap-2 text-xs text-ink-muted" aria-hidden>
      Quiet
      <span className="h-2.5 w-24 rounded-full" style={{ background: `linear-gradient(90deg, ${heat(0, 0.55)}, ${heat(0.5, 0.55)}, ${heat(1, 0.55)})` }} />
      Busy
    </div>
  );
}
