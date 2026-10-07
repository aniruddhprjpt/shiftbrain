"use client";

import { useFormState } from "react-dom";
import { saveStaffAction, type StaffFormState } from "@/app/(dashboard)/actions";
import { ButtonLink } from "@/components/ui/Button";
import { Field, FormError } from "@/components/ui/Field";
import { SubmitButton } from "@/components/ui/SubmitButton";
import type { StaffMember } from "@/lib/api";
import { formatUkPhone } from "@/lib/format";

const SENIORITY = ["New starter", "Settled in", "Experienced", "Senior", "Most senior / supervisor"];

export function StaffForm({ staff }: { staff?: StaffMember }) {
  const [state, action] = useFormState<StaffFormState, FormData>(saveStaffAction.bind(null, staff?.id ?? null), {});
  const err = state.fieldErrors ?? {};

  return (
    <form action={action} className="card space-y-6 p-6 sm:p-8">
      <FormError message={state.error ?? err.non_field_errors} />

      <Field label="Full name" name="name" defaultValue={staff?.name} required maxLength={100} error={err.name} />

      <div className="grid gap-6 sm:grid-cols-2">
        <Field label="Mobile" name="phone" type="tel" defaultValue={staff?.phone && formatUkPhone(staff.phone)} placeholder="07700 900123" error={err.phone} />
        <Field label="Email (optional)" name="email" type="email" defaultValue={staff?.email} error={err.email} />
      </div>

      <Field label="How should we contact them?" name="preferred_channel" error={err.preferred_channel}>
        <select id="preferred_channel" name="preferred_channel" className="input" defaultValue={staff?.preferred_channel ?? "sms"}>
          <option value="sms">Text message (SMS)</option>
          <option value="whatsapp">WhatsApp</option>
          <option value="email">Email</option>
        </select>
      </Field>

      <Field
        label="Roles"
        name="role_tags"
        defaultValue={staff?.role_tags.join(", ")}
        placeholder="barista, cashier"
        hint="Separate with commas. Used to match people to shifts."
        error={err.role_tags}
      />

      <div className="grid gap-6 sm:grid-cols-3">
        <Field
          label="Hourly rate (£)"
          name="hourly_rate"
          type="number"
          inputMode="decimal"
          step="0.01"
          min="0"
          defaultValue={staff?.hourly_rate ?? ""}
          placeholder="12.21"
          error={err.hourly_rate}
        />
        <Field
          label="Max hours / week"
          name="max_hours_week"
          type="number"
          inputMode="numeric"
          min="1"
          max="48"
          defaultValue={staff?.max_hours_week ?? 48}
          hint="48 is the legal maximum."
          error={err.max_hours_week}
        />
        <Field label="Experience" name="seniority_level" error={err.seniority_level}>
          <select id="seniority_level" name="seniority_level" className="input" defaultValue={staff?.seniority_level ?? 1}>
            {SENIORITY.map((label, i) => (
              <option key={label} value={i + 1}>
                {label}
              </option>
            ))}
          </select>
        </Field>
      </div>

      <div className="flex flex-col-reverse gap-3 border-t border-line pt-6 sm:flex-row sm:justify-end">
        <ButtonLink href="/staff" variant="ghost">
          Cancel
        </ButtonLink>
        <SubmitButton pendingText="Saving…">{staff ? "Save changes" : "Add to team"}</SubmitButton>
      </div>
    </form>
  );
}
