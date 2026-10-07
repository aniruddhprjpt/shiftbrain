"use server";

import { redirect } from "next/navigation";
import { ApiError, login, register, type BusinessType } from "@/lib/api";
import { setSession } from "@/lib/session";

export interface AuthFormState {
  error?: string;
  fieldErrors?: Record<string, string>;
}

const str = (form: FormData, key: string) => String(form.get(key) ?? "").trim();

export async function loginAction(_: AuthFormState, form: FormData): Promise<AuthFormState> {
  const email = str(form, "email");
  const password = String(form.get("password") ?? "");
  if (!email || !password) return { error: "Enter your email and password." };

  try {
    setSession(await login(email, password));
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) return { error: "That email and password don't match." };
    return { error: e instanceof ApiError ? e.message : "Something went wrong. Please try again." };
  }
  redirect("/schedule");
}

export async function signupAction(_: AuthFormState, form: FormData): Promise<AuthFormState> {
  try {
    const res = await register({
      email: str(form, "email"),
      password: String(form.get("password") ?? ""),
      business_name: str(form, "business_name"),
      business_type: (str(form, "business_type") || "cafe") as BusinessType,
      phone: str(form, "phone"),
    });
    setSession(res);
  } catch (e) {
    if (e instanceof ApiError && e.status === 400) return { fieldErrors: e.fieldErrors };
    return { error: e instanceof ApiError ? e.message : "Something went wrong. Please try again." };
  }
  redirect("/schedule"); // the Getting started checklist takes it from here
}
