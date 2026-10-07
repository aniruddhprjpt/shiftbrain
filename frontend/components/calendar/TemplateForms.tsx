"use client";

import { useEffect, useRef, useState } from "react";
import { useFormState } from "react-dom";
import { copyDayAction, createTemplateAction, type ActionState } from "@/app/(dashboard)/schedule/actions";
import { FormError } from "@/components/ui/Field";
import { SubmitButton } from "@/components/ui/SubmitButton";

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

export function AddTemplateForm({ weekday, roles }: { weekday: number; roles: string[] }) {
  const [state, action] = useFormState<ActionState, FormData>(createTemplateAction.bind(null, weekday), {});
  const formRef = useRef<HTMLFormElement>(null);
  const err = state.fieldErrors ?? {};
  const listId = `roles-${weekday}`;

  useEffect(() => {
    // Keep the times (people often add several roles for the same slot); clear role + headcount.
    if (state.ok && formRef.current) {
      const f = formRef.current;
      (f.elements.namedItem("role") as HTMLInputElement).value = "";
      (f.elements.namedItem("headcount") as HTMLInputElement).value = "1";
    }
  }, [state]);

  return (
    <form ref={formRef} action={action} className="space-y-2">
      <div className="flex flex-wrap items-end gap-2">
        <label className="text-xs text-ink-muted">
          From
          <input name="start_time" type="time" step={900} required defaultValue="09:00" className="input mt-1 w-[7rem] py-2 text-sm" />
        </label>
        <label className="text-xs text-ink-muted">
          To
          <input name="end_time" type="time" step={900} required defaultValue="17:00" className="input mt-1 w-[7rem] py-2 text-sm" />
        </label>
        <label className="text-xs text-ink-muted">
          People
          <input name="headcount" type="number" min={1} max={20} defaultValue={1} required className="input mt-1 w-[4.5rem] py-2 text-sm" />
        </label>
        <label className="min-w-[9rem] flex-1 text-xs text-ink-muted">
          Role <span className="text-ink-faint">(blank = anyone)</span>
          <input name="role" list={listId} maxLength={30} placeholder="e.g. barista" className="input mt-1 py-2 text-sm" />
          <datalist id={listId}>
            {roles.map((r) => (
              <option key={r} value={r} />
            ))}
          </datalist>
        </label>
        <SubmitButton pendingText="Adding…" className="min-h-[40px]">
          Add
        </SubmitButton>
      </div>
      <FormError message={state.error ?? Object.values(err)[0]} />
    </form>
  );
}

export function CopyDayForm({ weekday }: { weekday: number }) {
  const [open, setOpen] = useState(false);
  const [state, action] = useFormState<ActionState, FormData>(copyDayAction.bind(null, weekday), {});

  useEffect(() => {
    if (state.ok) setOpen(false);
  }, [state]);

  if (!open) {
    return (
      <button type="button" onClick={() => setOpen(true)} className="text-sm text-accent underline-offset-2 hover:underline">
        Copy to other days…
      </button>
    );
  }
  return (
    <form action={action} className="space-y-3 rounded-btn bg-canvas p-3">
      <p className="text-sm">
        Make these days the same as {DAYS[weekday]} <span className="text-ink-muted">(replaces what they have)</span>:
      </p>
      <div className="flex flex-wrap gap-x-4 gap-y-2">
        {DAYS.map((d, i) =>
          i === weekday ? null : (
            <label key={d} className="flex items-center gap-1.5 text-sm">
              <input type="checkbox" name="to" value={i} defaultChecked={weekday < 5 ? i < 5 : i >= 5} className="h-4 w-4 accent-accent" />
              {d.slice(0, 3)}
            </label>
          ),
        )}
      </div>
      <FormError message={state.error} />
      <div className="flex gap-2">
        <SubmitButton pendingText="Copying…" className="min-h-[40px]">
          Copy
        </SubmitButton>
        <button type="button" onClick={() => setOpen(false)} className="px-3 text-sm text-ink-muted">
          Cancel
        </button>
      </div>
    </form>
  );
}
