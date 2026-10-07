"use client";

import { useFormState } from "react-dom";
import { simulateTextAction, type SimulateState } from "@/app/(dashboard)/settings/dev-actions";
import { SubmitButton } from "@/components/ui/SubmitButton";

/** Development helper: lets you play the part of a staff member texting YES / NO / SICK. */
export function TextSimulator() {
  const [state, action] = useFormState<SimulateState, FormData>(simulateTextAction, {});
  return (
    <section className="rounded-card border border-dashed border-ink-faint/50 p-5" aria-labelledby="sim-heading">
      <h2 id="sim-heading" className="font-semibold">
        Simulate an incoming text <span className="ml-1 rounded bg-line px-1.5 py-0.5 text-xs font-normal text-ink-muted">dev only</span>
      </h2>
      <p className="mt-1 text-sm text-ink-muted">Pretend someone texted your ShiftBrain number — e.g. a staff member replying YES, or texting SICK.</p>
      <form action={action} className="mt-4 flex flex-col gap-2 sm:flex-row">
        <input name="from" type="tel" required placeholder="From: 07700 900123" className="input sm:w-48" />
        <input name="body" required placeholder="Message: YES" className="input flex-1" />
        <SubmitButton pendingText="Sending…">Send</SubmitButton>
      </form>
      {state.result && <p className="mt-2 text-sm text-ink-muted">Handled as: <code>{state.result}</code></p>}
      {state.error && <p className="mt-2 text-sm text-danger">{state.error}</p>}
    </section>
  );
}
