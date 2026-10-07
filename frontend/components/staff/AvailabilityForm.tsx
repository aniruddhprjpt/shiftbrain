"use client";

import Link from "next/link";
import { useEffect, useState, useTransition } from "react";
import type { AvailabilitySubmission, DayAvailability, DayKey, PortalWeek, WeekDays } from "@/lib/api";
import { DAY_KEYS, DAY_NAMES, dayStatus, defaultDays, toWeekDays, withStatus, type DayStatus } from "@/lib/availability";
import { formatDayShort, formatTime, weekLabel } from "@/lib/format";
import type { SaveAvailabilityResult } from "@/lib/save-availability";

type Mode = "week" | "usual";

/** "staff" = their own magic-link page (fixed save bar, "you" copy). "owner" = editing on someone's behalf. */
type Audience = "staff" | "owner";

function copy(audience: Audience, firstName: string) {
  return audience === "staff"
    ? {
        tabUsual: "My usual week",
        sent: "✓ You've sent this week. Change anything and send again.",
        fromPattern: "Filled in from your usual week. Check it, then send.",
        none: "We've assumed you can do every day. Change any that don't work, then send.",
        usualIntro: (has: boolean) =>
          has
            ? "Your normal week. We use it whenever you don't send a specific week."
            : "Set this once — e.g. never Mondays — and we'll use it whenever you don't send a specific week.",
        alsoPattern: "Also make this my usual week",
        saveWeek: "Send availability",
        saving: "Sending…",
        saved: "Sent ✓",
        toastWeek: `Sent — thanks, ${firstName}!`,
      }
    : {
        tabUsual: `${firstName}'s usual week`,
        sent: "✓ Saved for this week.",
        fromPattern: `Showing ${firstName}'s usual week — they haven't sent this one.`,
        none: `${firstName} hasn't replied — assumed free every day.`,
        usualIntro: () => `Used for any week ${firstName} doesn't send. Changing it doesn't touch weeks they've already sent.`,
        alsoPattern: `Also make this ${firstName}'s usual week`,
        saveWeek: "Save week",
        saving: "Saving…",
        saved: "Saved ✓",
        toastWeek: "Saved",
      };
}

const STATUS_OPTIONS: { value: DayStatus; label: string; on: string }[] = [
  { value: "yes", label: "Can do", on: "border-success bg-success text-white" },
  { value: "rather_not", label: "Rather not", on: "border-warning bg-warning text-white" },
  { value: "no", label: "Can't", on: "border-danger bg-danger text-white" },
];

export function AvailabilityForm({
  data,
  firstName,
  save: saveAction,
  audience = "staff",
}: {
  data: PortalWeek;
  firstName: string;
  /** A bound server action. */
  save: (input: AvailabilitySubmission) => Promise<SaveAvailabilityResult>;
  audience?: Audience;
}) {
  const t = copy(audience, firstName);
  const [mode, setMode] = useState<Mode>("week");
  const [weekDays, setWeekDays] = useState<WeekDays>(() => toWeekDays(data.days));
  const [usualDays, setUsualDays] = useState<WeekDays>(() => data.pattern ?? defaultDays());
  const [weekNotes, setWeekNotes] = useState(data.notes);
  const [usualNotes, setUsualNotes] = useState(data.pattern_notes);
  const [saveAsPattern, setSaveAsPattern] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [sentAt, setSentAt] = useState(data.submitted_at);
  const [hasPattern, setHasPattern] = useState(data.pattern !== null);
  const [error, setError] = useState<string>();
  const [dayErrors, setDayErrors] = useState<Record<string, string>>({});
  const [toast, setToast] = useState<string>();
  const [pending, startTransition] = useTransition();

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(undefined), 3000);
    return () => clearTimeout(t);
  }, [toast]);

  const days = mode === "week" ? weekDays : usualDays;
  const notes = mode === "week" ? weekNotes : usualNotes;

  function updateDay(key: DayKey, next: DayAvailability) {
    (mode === "week" ? setWeekDays : setUsualDays)((prev) => ({ ...prev, [key]: next }));
    setDayErrors(({ [key]: _, ...rest }) => rest);
    setDirty(true);
  }

  function save() {
    setError(undefined);
    startTransition(async () => {
      const res = await saveAction(
        mode === "week"
          ? { week_start: data.week_start, days: weekDays, notes: weekNotes, save_as_pattern: saveAsPattern }
          : { recurring: true, days: usualDays, notes: usualNotes },
      );
      if (!res.ok) {
        setError(res.error);
        setDayErrors(res.dayErrors ?? {});
        return;
      }
      setDirty(false);
      setDayErrors({});
      if (mode === "week") {
        setSentAt(res.submittedAt);
        if (saveAsPattern) {
          setUsualDays(weekDays);
          setHasPattern(true);
        }
      } else {
        setHasPattern(true);
      }
      setToast(mode === "week" ? t.toastWeek : "Usual week saved");
    });
  }

  function confirmLeave(e: React.MouseEvent) {
    if (dirty && !window.confirm("You haven't sent your changes yet. Leave without sending?")) e.preventDefault();
  }

  return (
    <section aria-labelledby="availability-heading">
      <h2 id="availability-heading" className="sr-only">
        Your availability
      </h2>

      <div role="tablist" className="grid grid-cols-2 gap-1 rounded-btn bg-line/60 p-1">
        {(["week", "usual"] as const).map((m) => (
          <button
            key={m}
            role="tab"
            aria-selected={mode === m}
            onClick={() => {
              setMode(m);
              setError(undefined);
            }}
            className={`min-h-[40px] rounded-[6px] text-[15px] font-medium transition-colors ${mode === m ? "bg-white text-ink shadow-card" : "text-ink-muted"}`}
          >
            {m === "week" ? "A specific week" : t.tabUsual}
          </button>
        ))}
      </div>

      {mode === "week" ? (
        <>
          <nav aria-label="Choose week" className="-mx-4 mt-5 flex gap-2 overflow-x-auto px-4 pb-1 [scrollbar-width:none]">
            {data.weeks.map((w) => {
              const active = w === data.week_start;
              return (
                <Link
                  key={w}
                  href={`?week=${w}`}
                  scroll={false}
                  replace
                  onClick={confirmLeave}
                  aria-current={active ? "true" : undefined}
                  className={`shrink-0 rounded-full px-4 py-2 text-sm font-medium transition-colors ${active ? "bg-ink text-white" : "bg-white text-ink-muted ring-1 ring-line"}`}
                >
                  {weekLabel(w, data.weeks[0] ?? w)}
                </Link>
              );
            })}
          </nav>
          <p className="mt-4 text-sm text-ink-muted">
            {sentAt ? t.sent : data.source === "pattern" ? t.fromPattern : t.none}
          </p>
        </>
      ) : (
        <p className="mt-5 text-sm text-ink-muted">{t.usualIntro(hasPattern)}</p>
      )}

      <ul className="mt-4 space-y-3">
        {DAY_KEYS.map((key) => (
          <DayRow
            key={key}
            label={mode === "week" ? formatDayShort(data.days[key].date) : DAY_NAMES[key]}
            day={days[key]}
            timeOff={mode === "week" ? data.days[key].time_off : null}
            error={dayErrors[key]}
            onChange={(next) => updateDay(key, next)}
          />
        ))}
      </ul>

      <label htmlFor="notes" className="mt-6 block text-sm font-medium">
        Anything else? <span className="font-normal text-ink-muted">(optional)</span>
      </label>
      <textarea
        id="notes"
        rows={2}
        maxLength={500}
        value={notes}
        onChange={(e) => {
          (mode === "week" ? setWeekNotes : setUsualNotes)(e.target.value);
          setDirty(true);
        }}
        placeholder={mode === "week" ? "e.g. Can stay late on Friday if needed" : "e.g. Uni on Monday mornings"}
        className="input mt-1.5 resize-none"
      />

      <div
        className={
          audience === "staff"
            ? "fixed inset-x-0 bottom-0 z-10 border-t border-line bg-white/95 px-4 pb-[max(1rem,env(safe-area-inset-bottom))] pt-3 backdrop-blur"
            : "mt-6"
        }
      >
        <div className={`space-y-3 ${audience === "staff" ? "mx-auto max-w-md" : ""}`}>
          {error && (
            <p role="alert" className="text-sm text-danger">
              {error}
            </p>
          )}
          {mode === "week" && (
            <label className="flex items-center gap-2.5 text-sm text-ink-muted">
              <input type="checkbox" checked={saveAsPattern} onChange={(e) => setSaveAsPattern(e.target.checked)} className="h-5 w-5 rounded accent-accent" />
              {t.alsoPattern}
            </label>
          )}
          <button
            type="button"
            onClick={save}
            disabled={pending}
            className="min-h-[48px] w-full rounded-btn bg-accent text-base font-semibold text-white transition-colors hover:bg-accent-hover disabled:opacity-60"
          >
            {pending ? t.saving : mode === "week" ? (sentAt && !dirty ? t.saved : t.saveWeek) : "Save usual week"}
          </button>
        </div>
      </div>

      <div aria-live="polite" className="pointer-events-none fixed inset-x-0 top-4 z-20 flex justify-center px-4">
        {toast && <p className="rounded-full bg-ink px-5 py-2.5 text-sm font-medium text-white shadow-card">{toast}</p>}
      </div>
    </section>
  );
}

function DayRow({
  label,
  day,
  timeOff,
  error,
  onChange,
}: {
  label: string;
  day: DayAvailability;
  timeOff: "pending" | "approved" | "declined" | null;
  error?: string;
  onChange: (day: DayAvailability) => void;
}) {
  const status = dayStatus(day);
  const [showHours, setShowHours] = useState(day.start !== null);

  if (timeOff === "approved") {
    return (
      <li className="card flex min-h-[64px] items-center justify-between px-4 py-3">
        <span className="font-medium">{label}</span>
        <span className="rounded-full bg-accent-soft px-3 py-1 text-sm font-medium text-accent">Time off ✓</span>
      </li>
    );
  }

  return (
    <li className={`card px-4 py-3 ${error ? "ring-1 ring-danger" : ""}`}>
      <div className="flex items-center gap-3">
        <span className="w-[4.5rem] shrink-0 font-medium">{label}</span>
        <div role="radiogroup" aria-label={label} className="grid flex-1 grid-cols-3 gap-1.5">
          {STATUS_OPTIONS.map((opt) => {
            const on = status === opt.value;
            return (
              <button
                key={opt.value}
                type="button"
                role="radio"
                aria-checked={on}
                onClick={() => onChange(withStatus(day, opt.value))}
                className={`min-h-[44px] rounded-btn border px-1 text-[13px] font-medium leading-tight transition-colors ${on ? opt.on : "border-line bg-white text-ink-muted"}`}
              >
                {opt.label}
              </button>
            );
          })}
        </div>
      </div>

      {status !== "no" && (
        <div className="mt-2 pl-[5.25rem]">
          {showHours ? (
            <div className="flex items-center gap-2">
              <input
                type="time"
                step={900}
                aria-label={`${label} from`}
                value={day.start ?? ""}
                onChange={(e) => onChange({ ...day, start: e.target.value || null })}
                className="input w-[6.5rem] px-2 py-1.5 text-sm"
              />
              <span className="text-ink-faint">–</span>
              <input
                type="time"
                step={900}
                aria-label={`${label} until`}
                value={day.end ?? ""}
                onChange={(e) => onChange({ ...day, end: e.target.value || null })}
                className="input w-[6.5rem] px-2 py-1.5 text-sm"
              />
              <button
                type="button"
                onClick={() => {
                  onChange({ ...day, start: null, end: null });
                  setShowHours(false);
                }}
                className="px-1 text-sm text-ink-muted"
              >
                Any time
              </button>
            </div>
          ) : (
            <button type="button" onClick={() => setShowHours(true)} className="py-1 text-sm text-ink-muted underline-offset-2 hover:underline">
              {day.start && day.end ? `${formatTime(day.start)}–${formatTime(day.end)}` : "Any time · set hours"}
            </button>
          )}
        </div>
      )}

      {timeOff === "pending" && <p className="mt-2 pl-[5.25rem] text-sm text-accent">Time off requested</p>}
      {error && <p className="mt-2 text-sm text-danger">{error}</p>}
    </li>
  );
}
