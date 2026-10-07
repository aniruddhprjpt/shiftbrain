"use client";

import { useEffect, useRef, useState } from "react";
import { useFormState } from "react-dom";
import { cancelTimeOffAction, requestTimeOffAction, type TimeOffFormState } from "@/app/(staff)/s/[token]/actions";
import { ConfirmButton } from "@/components/staff/ConfirmButton";
import { Field, FormError } from "@/components/ui/Field";
import { SubmitButton } from "@/components/ui/SubmitButton";
import type { TimeOffRequest, TimeOffStatus } from "@/lib/api";
import { formatDateRange } from "@/lib/format";

const STATUS: Record<TimeOffStatus, { label: string; className: string }> = {
  pending: { label: "Waiting", className: "bg-warning-soft text-[#B45309]" },
  approved: { label: "Approved", className: "bg-success-soft text-[#15803D]" },
  declined: { label: "Declined", className: "bg-danger-soft text-danger" },
};

export function TimeOffSection({ token, requests }: { token: string; requests: TimeOffRequest[] }) {
  const [open, setOpen] = useState(false);
  const [state, action] = useFormState<TimeOffFormState, FormData>(requestTimeOffAction.bind(null, token), {});
  const formRef = useRef<HTMLFormElement>(null);
  const err = state.fieldErrors ?? {};
  // Local date, good enough for the picker; the server enforces the business's own "today".
  const today = new Date(Date.now() - new Date().getTimezoneOffset() * 60_000).toISOString().slice(0, 10);

  useEffect(() => {
    if (state.ok) {
      formRef.current?.reset();
      setOpen(false);
    }
  }, [state]);

  return (
    <section aria-labelledby="time-off-heading" className="mt-10">
      <h2 id="time-off-heading" className="text-lg font-semibold">
        Time off
      </h2>

      {requests.length > 0 && (
        <ul className="mt-3 space-y-2">
          {requests.map((r) => (
            <li key={r.id} className="card flex items-center gap-3 px-4 py-3">
              <div className="min-w-0 flex-1">
                <p className="font-medium">{formatDateRange(r.start_date, r.end_date)}</p>
                <p className="truncate text-sm text-ink-muted">{r.reason}</p>
              </div>
              <span className={`rounded-full px-2.5 py-1 text-xs font-medium ${STATUS[r.status].className}`}>{STATUS[r.status].label}</span>
              {r.status === "pending" && (
                <form action={cancelTimeOffAction.bind(null, token, r.id)}>
                  <ConfirmButton message="Cancel this request?" className="px-1 text-sm text-ink-muted hover:text-ink">
                    Cancel
                  </ConfirmButton>
                </form>
              )}
            </li>
          ))}
        </ul>
      )}

      {open ? (
        <form ref={formRef} action={action} className="card mt-3 space-y-4 p-4">
          <FormError message={state.error} />
          <div className="grid grid-cols-2 gap-3">
            <Field label="First day off" name="start_date" type="date" min={today} required error={err.start_date} />
            <Field label="Last day off" name="end_date" type="date" min={today} error={err.end_date} hint="Blank = one day" />
          </div>
          <Field label="Reason" name="reason" maxLength={300} required placeholder="e.g. Holiday, exam, wedding" error={err.reason} />
          <div className="flex gap-2">
            <SubmitButton pendingText="Sending…" className="flex-1">
              Ask for time off
            </SubmitButton>
            <button type="button" onClick={() => setOpen(false)} className="px-3 text-[15px] text-ink-muted">
              Close
            </button>
          </div>
        </form>
      ) : (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="mt-3 min-h-[48px] w-full rounded-btn border border-dashed border-ink-faint/50 bg-white text-[15px] font-medium text-ink-muted transition-colors hover:border-accent hover:text-accent"
        >
          + Ask for time off
        </button>
      )}
      {state.ok && !open && <p className="mt-2 text-sm text-success">Request sent. Your manager will let you know.</p>}
    </section>
  );
}
