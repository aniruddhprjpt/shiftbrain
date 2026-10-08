"use client";

import Link from "next/link";
import { useFormState } from "react-dom";
import { AuthCard } from "@/components/layout/AuthCard";
import { Field, FormError } from "@/components/ui/Field";
import { SubmitButton } from "@/components/ui/SubmitButton";
import { BILLING_ENABLED } from "@/lib/site";
import { signupAction, type AuthFormState } from "@/app/(marketing)/actions";

const BUSINESS_TYPES = [
  ["cafe", "Cafe"],
  ["restaurant", "Restaurant"],
  ["retail", "Retail shop"],
  ["salon", "Salon"],
  ["other", "Something else"],
] as const;

export function SignupForm() {
  const [state, action] = useFormState<AuthFormState, FormData>(signupAction, {});
  const err = state.fieldErrors ?? {};
  return (
    <AuthCard
      title={BILLING_ENABLED ? "Start your free trial" : "Create your account"}
      subtitle={BILLING_ENABLED ? "14 days of everything. No card needed." : "Free during early access. No card needed."}
      footer={
        <>
          Already have an account?{" "}
          <Link href="/login" className="font-medium text-accent hover:underline">
            Log in
          </Link>
        </>
      }
    >
      <form action={action} className="space-y-5">
        <FormError message={state.error} />
        <Field label="Business name" name="business_name" autoComplete="organization" placeholder="e.g. Bean There Cafe" required error={err.business_name} />
        <Field label="Type of business" name="business_type" error={err.business_type}>
          <select id="business_type" name="business_type" className="input" defaultValue="cafe">
            {BUSINESS_TYPES.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Your email" name="email" type="email" autoComplete="email" required error={err.email} />
        <Field label="Password" name="password" type="password" autoComplete="new-password" minLength={8} required error={err.password} hint="At least 8 characters." />
        <Field label="Mobile (optional)" name="phone" type="tel" autoComplete="tel" placeholder="07700 900123" error={err.phone} hint="We'll text you if nobody can cover a shift." />
        <SubmitButton pendingText="Creating your account…" className="w-full">
          Create account
        </SubmitButton>
        <p className="text-center text-xs text-ink-muted">
          By creating an account you agree to our{" "}
          <Link href="/terms" className="underline hover:text-ink">
            terms
          </Link>{" "}
          and{" "}
          <Link href="/privacy" className="underline hover:text-ink">
            privacy policy
          </Link>
          .
        </p>
      </form>
    </AuthCard>
  );
}
