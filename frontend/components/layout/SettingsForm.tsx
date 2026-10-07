"use client";

import { useFormState } from "react-dom";
import { saveSettingsAction, type SettingsState } from "@/app/(dashboard)/settings/actions";
import { Field, FormError } from "@/components/ui/Field";
import { SubmitButton } from "@/components/ui/SubmitButton";
import type { User } from "@/lib/api";
import { formatUkPhone } from "@/lib/format";

export function SettingsForm({ me }: { me: User & { business: NonNullable<User["business"]> } }) {
  const [state, action] = useFormState<SettingsState, FormData>(saveSettingsAction, {});
  const err = state.fieldErrors ?? {};
  return (
    <form action={action} className="card space-y-6 p-6">
      <FormError message={state.error} />
      <Field label="Business name" name="name" defaultValue={me.business.name} required maxLength={120} error={err.name} />
      <Field
        label="Your mobile"
        name="phone"
        type="tel"
        defaultValue={me.phone ? formatUkPhone(me.phone) : ""}
        placeholder="07700 900123"
        hint="We text you if nobody can cover a shift."
        error={err.phone}
      />
      <label className="flex items-start gap-3">
        <input type="checkbox" name="shift_reminders" defaultChecked={me.business.shift_reminders} className="mt-0.5 h-5 w-5 accent-accent" />
        <span>
          <span className="block text-sm font-medium">Shift reminders</span>
          <span className="block text-sm text-ink-muted">Text everyone at 6pm the evening before they work — one message per person, however many shifts.</span>
        </span>
      </label>
      <div className="flex items-center gap-4 border-t border-line pt-6">
        <SubmitButton pendingText="Saving…">Save settings</SubmitButton>
        {state.ok && <span className="text-sm text-[#15803D]">Saved ✓</span>}
      </div>
    </form>
  );
}
