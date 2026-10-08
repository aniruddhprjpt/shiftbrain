"use client";

import { useState } from "react";
import type { Schedule, ScheduleShift } from "@/lib/api";
import { heat, staffColor } from "@/lib/colors";
import { addDays, formatDayShort, formatTime } from "@/lib/format";
import { ShiftDialog, type ShiftDraft } from "./ShiftDialog";

type Editing = { shift: ScheduleShift } | { draft: ShiftDraft } | null;

/** Average predicted level over the hours a shift band covers (overnight bands spill into the next day). */
function bandLevel(levels: Record<string, number>, date: string, start: string, end: string): number | null {
  const startHour = Number(start.slice(0, 2));
  let endHour = Number(end.slice(0, 2)) + (end.slice(3) === "00" ? 0 : 1);
  if (end <= start) endHour += 24;
  const found: number[] = [];
  for (let h = startHour; h < endHour; h++) {
    const v = levels[`${h >= 24 ? addDays(date, 1) : date}|${h % 24}`];
    if (v !== undefined) found.push(v);
  }
  return found.length ? found.reduce((a, b) => a + b, 0) / found.length : null;
}

/** Days across, shift times down, people as coloured pills. Click a pill to change it.
 *  With sales data, each cell is tinted green → amber → red by predicted busyness. */
export function WeekGrid({ schedule, roles, levels }: { schedule: Schedule; roles: string[]; levels?: Record<string, number> }) {
  const [editing, setEditing] = useState<Editing>(null);
  const week = schedule.week_start;
  const days = Array.from({ length: 7 }, (_, i) => addDays(week, i));

  const bands = Array.from(new Set(schedule.shifts.map((s) => `${s.start_time}-${s.end_time}`))).sort();
  const cell = new Map<string, ScheduleShift[]>();
  for (const s of schedule.shifts) {
    const key = `${s.date}|${s.start_time}-${s.end_time}`;
    cell.set(key, [...(cell.get(key) ?? []), s]);
  }

  return (
    <>
      <div className="card overflow-x-auto">
        <table className="w-full min-w-[680px] table-fixed border-collapse text-sm">
          <thead>
            <tr className="border-b border-line text-ink-muted">
              <th scope="col" className="w-[4.5rem] px-2 py-3 text-left font-medium">
                <span className="sr-only">Shift time</span>
              </th>
              {days.map((d) => (
                <th key={d} scope="col" className="px-1.5 py-3 text-center font-medium">
                  {formatDayShort(d)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {bands.map((band) => {
              const [start = "", end = ""] = band.split("-");
              return (
                <tr key={band} className="border-b border-line align-top last:border-0">
                  <th scope="row" className="px-2 py-3 text-left text-xs font-medium tabular-nums text-ink-muted">
                    {formatTime(start)}
                    <br />– {formatTime(end)}
                  </th>
                  {days.map((d) => {
                    const shifts = cell.get(`${d}|${band}`) ?? [];
                    const level = levels ? bandLevel(levels, d, start, end) : null;
                    return (
                      <td
                        key={d}
                        className="group px-1 py-2"
                        style={level !== null ? { background: heat(level) } : undefined}
                        title={level !== null ? `Predicted: ${level >= 0.66 ? "busy" : level >= 0.33 ? "steady" : "quiet"}` : undefined}
                      >
                        <div className="flex flex-col gap-1">
                          {shifts.map((s) => (
                            <Pill key={s.id} shift={s} onClick={() => setEditing({ shift: s })} />
                          ))}
                          <button
                            type="button"
                            onClick={() => setEditing({ draft: { date: d, start, end, role: "" } })}
                            className="rounded-full py-0.5 text-xs text-ink-faint opacity-0 transition-opacity hover:bg-canvas hover:text-accent focus:opacity-100 group-hover:opacity-100"
                            aria-label={`Add a shift on ${formatDayShort(d)} ${formatTime(start)}–${formatTime(end)}`}
                          >
                            +
                          </button>
                        </div>
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <button
        type="button"
        onClick={() => setEditing({ draft: { date: week, start: "09:00", end: "17:00", role: "" } })}
        className="mt-3 text-sm text-accent underline-offset-2 hover:underline"
      >
        + Add a one-off shift
      </button>

      {editing && (
        <ShiftDialog
          scheduleId={schedule.id}
          weekStart={week}
          roles={roles}
          published={schedule.status === "published"}
          shift={"shift" in editing ? editing.shift : undefined}
          draft={"draft" in editing ? editing.draft : undefined}
          onClose={() => setEditing(null)}
        />
      )}
    </>
  );
}

function Pill({ shift, onClick }: { shift: ScheduleShift; onClick: () => void }) {
  const warn = shift.staff_id !== null && shift.warnings.length > 0;
  const role = shift.role_required;
  if (shift.staff_id === null) {
    return (
      <button
        type="button"
        onClick={onClick}
        title="Nobody assigned — click to pick someone"
        className="w-full truncate rounded-full border border-dashed border-danger/60 bg-white px-2 py-1 text-left text-xs font-medium text-danger transition-colors hover:bg-danger-soft"
      >
        Unfilled{role && <span className="font-normal capitalize"> · {role}</span>}
      </button>
    );
  }
  const title = [
    shift.staff_name,
    role && `Role: ${role}`,
    shift.is_override ? "Set by you" : shift.confidence !== null && `${Math.round(shift.confidence * 100)}% match`,
    ...shift.warnings.map((w) => `⚠ ${w}`),
  ]
    .filter(Boolean)
    .join("\n");
  return (
    <button
      type="button"
      onClick={onClick}
      title={title}
      className={`flex w-full items-center gap-1 rounded-full px-2 py-1 text-left text-xs font-medium ring-1 transition-[filter] hover:brightness-95 ${staffColor(shift.staff_id)} ${warn ? "!ring-2 !ring-danger/70" : ""}`}
    >
      {/* The name is what owners scan for, so it never truncates before the role does. */}
      <span className="shrink-0">{shift.staff_name?.split(" ")[0]}</span>
      {role && <span className="hidden min-w-0 truncate font-normal capitalize opacity-70 sm:inline">· {role}</span>}
      {shift.is_override && <span className="ml-auto opacity-60" aria-label="Set by you">✎</span>}
      {warn && <span className={`${shift.is_override ? "" : "ml-auto"} text-danger`} aria-label="Has a warning">!</span>}
    </button>
  );
}
