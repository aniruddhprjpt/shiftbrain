"use client";

import Link from "next/link";
import { useFormState } from "react-dom";
import { AuthCard } from "@/components/layout/AuthCard";
import { Field, FormError } from "@/components/ui/Field";
import { SubmitButton } from "@/components/ui/SubmitButton";
import { loginAction, type AuthFormState } from "@/app/(marketing)/actions";

export function LoginForm() {
  const [state, action] = useFormState<AuthFormState, FormData>(loginAction, {});
  return (
    <AuthCard
      title="Welcome back"
      subtitle="Log in to manage your rota."
      footer={
        <>
          New to ShiftBrain?{" "}
          <Link href="/signup" className="font-medium text-accent hover:underline">
            Start your free trial
          </Link>
        </>
      }
    >
      <form action={action} className="space-y-5">
        <FormError message={state.error} />
        <Field label="Email" name="email" type="email" autoComplete="email" required />
        <Field label="Password" name="password" type="password" autoComplete="current-password" required />
        <SubmitButton pendingText="Logging in…" className="w-full">
          Log in
        </SubmitButton>
      </form>
    </AuthCard>
  );
}
