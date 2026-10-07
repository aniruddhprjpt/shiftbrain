"use client";

import { useEffect, useRef, useState, useTransition } from "react";
import { candidatesAction, deleteShiftAction, saveShiftAction } from "@/app/(dashboard)/schedule/actions";
import { Button } from "@/components/ui/Button";
import type { ScheduleShift, ShiftCandidate } from "@/lib/api";
import { addDays, formatDayFull } from "@/lib/format";

export type ShiftDraft = { date: string; start: string; end: string; role: string };

export function ShiftDialog({
  scheduleId,
  weekStart,
  shift,
  draft,
  roles,
  published,
  onClose,
}: {
  scheduleId: number;
  weekStart: string;
  published: boolean;
  shift?: ScheduleShift; // editing
  draft?: ShiftDraft; // adding
  roles: string[];
  onClose: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const [date, setDate] = useState(shift?.date ?? draft?.date ?? weekStart);
  const [start, setStart] = useState(shift?.start_time ?? draft?.start ?? "09:00");
  const [end, setEnd] = useState(shift?.end_time ?? draft?.end ?? "17:00");
  const [role, setRole] = useState(shift?.role_required ?? draft?.role ?? "");
  const [staffId, setStaffId] = useState<number | null>(shift?.staff_id ?? null);
  const [candidates, setCandidates] = useState<ShiftCandidate[] | null>(null);
  const [error, setError] = useState<string>();
  const [pending, startTransition] = useTransition();

  useEffect(() => {
    ref.current?.showModal();
  }, []);

  // Re-rank whenever the shift's shape changes.
  useEffect(() => {
    if (!start || !end) return;
    let cancelled = false;
    const t = setTimeout(() => {
      candidatesAction(scheduleId, { date, start, end, role, exclude: shift?.id })
        .then((rows) => !cancelled && setCandidates(rows))
        .catch(() => !cancelled && setCandidates([]));
    }, 200);
    return () => {
      cancelled = true;
      clearTimeout(t);
    };
  }, [scheduleId, date, start, end, role, shift?.id]);

  function save() {
    setError(undefined);
    if (start === end) return setError("Start and end can't be the same.");
    startTransition(async () => {
      const res = await saveShiftAction(shift?.id ?? null, {
        ...(shift ? {} : { schedule: scheduleId }),
        staff: staffId,
        date,
        start_time: start,
        end_time: end,
        role_required: role,
      });
      if (res.ok) ref.current?.close();
      else setError(res.error ?? Object.values(res.fieldErrors ?? {})[0] ?? "Couldn't save.");
    });
  }

  function remove() {
    if (!shift || !window.confirm("Delete this shift?")) return;
    startTransition(async () => {
      const res = await deleteShiftAction(shift.id);
      if (res.ok) ref.current?.close();
      else setError(res.error);
    });
  }

  const chosen = candidates?.find((c) => c.staff_id === staffId);

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      className="w-[calc(100%-2rem)] max-w-lg rounded-card bg-white p-0 text-ink shadow-card backdrop:bg-ink/30"
      aria-labelledby="shift-dialog-title"
    >
      <div className="max-h-[85vh] overflow-y-auto p-6">
        <h2 id="shift-dialog-title" className="text-lg font-semibold">
          {shift ? "Edit shift" : "Add shift"}
        </h2>

        <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <label className="col-span-2 text-xs text-ink-muted">
            Day
            <select value={date} onChange={(e) => setDate(e.target.value)} className="input mt-1 py-2 text-sm">
              {Array.from({ length: 7 }, (_, i) => addDays(weekStart, i)).map((d) => (
                <option key={d} value={d}>
                  {formatDayFull(d)}
                </option>
              ))}
            </select>
          </label>
          <label className="text-xs text-ink-muted">
            From
            <input type="time" step={900} value={start} onChange={(e) => setStart(e.target.value)} className="input mt-1 py-2 text-sm" />
          </label>
          <label className="text-xs text-ink-muted">
            To
            <input type="time" step={900} value={end} onChange={(e) => setEnd(e.target.value)} className="input mt-1 py-2 text-sm" />
          </label>
          <label className="col-span-2 text-xs text-ink-muted sm:col-span-4">
            Role <span className="text-ink-faint">(blank = anyone)</span>
            <input list="shift-dialog-roles" value={role} onChange={(e) => setRole(e.target.value)} className="input mt-1 py-2 text-sm" />
            <datalist id="shift-dialog-roles">
              {roles.map((r) => (
                <option key={r} value={r} />
              ))}
            </datalist>
          </label>
        </div>

        <fieldset className="mt-6">
          <legend className="text-sm font-medium">Who&apos;s working?</legend>
          <p className="text-xs text-ink-muted">Best fit first. You can pick anyone — we&apos;ll just flag any rules it breaks.</p>
          <ul className="mt-3 space-y-1.5">
            <CandidateOption checked={staffId === null} onSelect={() => setStaffId(null)} name="Nobody yet" detail="Leave this shift unfilled" />
            {candidates === null
              ? [0, 1, 2].map((i) => <li key={i} className="skeleton h-12" />)
              : candidates.map((c) => (
                  <CandidateOption
                    key={c.staff_id}
                    checked={staffId === c.staff_id}
                    onSelect={() => setStaffId(c.staff_id)}
                    name={c.name}
                    detail={c.problems.length ? c.problems.join(" · ") : `${Math.round(c.score * 100)}% match · ${c.hours_this_week}h this week`}
                    warn={c.problems.length > 0}
                  />
                ))}
          </ul>
        </fieldset>

        {chosen && chosen.problems.length > 0 && (
          <p className="mt-4 rounded-btn bg-warning-soft px-3 py-2 text-sm text-[#B45309]">
            Saving anyway will flag this shift: {chosen.problems.join(", ").toLowerCase()}.
          </p>
        )}
        {published && (
          <p className="mt-4 text-xs text-ink-muted">
            This rota is published. Anyone affected gets a message in about 2 minutes — several quick changes go out as one.
          </p>
        )}
        {error && (
          <p role="alert" className="mt-4 text-sm text-danger">
            {error}
          </p>
        )}

        <div className="mt-6 flex items-center gap-2 border-t border-line pt-5">
          {shift && (
            <button type="button" onClick={remove} disabled={pending} className="mr-auto text-sm text-ink-muted transition-colors hover:text-danger">
              Delete shift
            </button>
          )}
          <Button type="button" variant="ghost" className="ml-auto" onClick={() => ref.current?.close()}>
            Cancel
          </Button>
          <Button type="button" onClick={save} disabled={pending}>
            {pending ? "Saving…" : "Save"}
          </Button>
        </div>
      </div>
    </dialog>
  );
}

function CandidateOption({ checked, onSelect, name, detail, warn }: { checked: boolean; onSelect: () => void; name: string; detail: string; warn?: boolean }) {
  return (
    <li>
      <label
        className={`flex cursor-pointer items-center gap-3 rounded-btn px-3 py-2 ring-1 transition-colors ${checked ? "bg-accent-soft ring-accent" : "ring-line hover:bg-canvas"}`}
      >
        <input type="radio" name="shift-staff" checked={checked} onChange={onSelect} className="h-4 w-4 accent-accent" />
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-medium">{name}</span>
          <span className={`block truncate text-xs ${warn ? "text-danger" : "text-ink-muted"}`}>{detail}</span>
        </span>
      </label>
    </li>
  );
}
