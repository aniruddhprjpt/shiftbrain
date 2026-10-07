"use client";

import { useState } from "react";
import { useFormState } from "react-dom";
import { callOutAction, type SimpleState } from "@/app/(staff)/s/[token]/actions";
import { SubmitButton } from "@/components/ui/SubmitButton";
import type { PortalShift } from "@/lib/api";
import { formatDayFull, formatTime } from "@/lib/format";

/** One upcoming shift, with a calm "Can't make it" path. */
export function ShiftCallout({ token, shift }: { token: string; shift: PortalShift }) {
  const [open, setOpen] = useState(false);
  const [state, action] = useFormState<SimpleState, FormData>(callOutAction.bind(null, token, shift.id), {});

  return (
    <li className="card px-4 py-3">
      <div className="flex items-center justify-between gap-3">
        <span className="font-medium">{formatDayFull(shift.date)}</span>
        <span className="text-[15px] tabular-nums text-ink-muted">
          {formatTime(shift.start_time)}–{formatTime(shift.end_time)}
          {shift.role && <span className="capitalize"> · {shift.role}</span>}
        </span>
      </div>
      {shift.can_call_out && !open && (
        <button type="button" onClick={() => setOpen(true)} className="mt-1 py-1 text-sm text-ink-muted underline-offset-2 hover:text-danger hover:underline">
          Can&apos;t make it?
        </button>
      )}
      {open && (
        <form action={action} className="mt-3 space-y-3 border-t border-line pt-3">
          <label htmlFor={`reason-${shift.id}`} className="block text-sm font-medium">
            What&apos;s up? <span className="font-normal text-ink-muted">(optional)</span>
          </label>
          <input id={`reason-${shift.id}`} name="reason" maxLength={200} placeholder="e.g. Ill, family emergency" className="input" />
          <p className="text-sm text-ink-muted">We&apos;ll find someone to cover and let your manager know straight away.</p>
          {state.error && (
            <p role="alert" className="text-sm text-danger">
              {state.error}
            </p>
          )}
          <div className="flex gap-2">
            <SubmitButton pendingText="Sending…" className="flex-1 !bg-danger hover:!bg-danger/90">
              I can&apos;t make this shift
            </SubmitButton>
            <button type="button" onClick={() => setOpen(false)} className="px-3 text-[15px] text-ink-muted">
              Keep it
            </button>
          </div>
        </form>
      )}
    </li>
  );
}
