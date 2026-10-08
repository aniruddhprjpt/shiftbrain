import type { Metadata } from "next";
import { OpeningSoon } from "@/components/auth/OpeningSoon";
import { SignupForm } from "@/components/auth/SignupForm";
import { apiConfigured } from "@/lib/site";

export const metadata: Metadata = { title: "Sign up" };
export const dynamic = "force-dynamic"; // reads API_URL at request time

export default function SignupPage() {
  return apiConfigured() ? <SignupForm /> : <OpeningSoon />;
}
