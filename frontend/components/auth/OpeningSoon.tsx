import Link from "next/link";
import { AuthCard } from "@/components/layout/AuthCard";
import { ButtonLink } from "@/components/ui/Button";

/** Shown instead of login/signup while the website is live but the backend isn't connected yet. */
export function OpeningSoon() {
  return (
    <AuthCard
      title="Opening soon"
      subtitle="ShiftBrain accounts open shortly. We're putting the finishing touches on."
      footer={
        <Link href="/" className="font-medium text-accent hover:underline">
          ← Back to the homepage
        </Link>
      }
    >
      <p className="text-[15px] text-ink-muted">In the meantime, have a look at how it works and what it costs.</p>
      <ButtonLink href="/#pricing" variant="secondary" className="mt-6 w-full">
        See how it works
      </ButtonLink>
    </AuthCard>
  );
}
