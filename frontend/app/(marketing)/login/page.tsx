import type { Metadata } from "next";
import { LoginForm } from "@/components/auth/LoginForm";
import { OpeningSoon } from "@/components/auth/OpeningSoon";
import { apiConfigured } from "@/lib/site";

export const metadata: Metadata = { title: "Log in" };
export const dynamic = "force-dynamic"; // reads API_URL at request time

export default function LoginPage() {
  return apiConfigured() ? <LoginForm /> : <OpeningSoon />;
}
