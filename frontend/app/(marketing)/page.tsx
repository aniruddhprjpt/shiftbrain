import { ButtonLink } from "@/components/ui/Button";

// Placeholder until the full landing page in Phase 7.
export default function Home() {
  return (
    <main className="mx-auto flex min-h-screen max-w-2xl flex-col items-center justify-center px-6 text-center">
      <p className="mb-4 text-sm font-semibold uppercase tracking-wider text-accent">ShiftBrain</p>
      <h1 className="text-4xl font-bold tracking-tight sm:text-5xl">Stop building rotas. Let AI do it.</h1>
      <p className="mt-5 text-lg text-ink-muted">
        Your team sends availability from their phones. ShiftBrain builds a fair, legal rota in seconds.
      </p>
      <div className="mt-10 flex flex-col gap-3 sm:flex-row">
        <ButtonLink href="/signup">Start free — 14 days, no card</ButtonLink>
        <ButtonLink href="/login" variant="secondary">
          Log in
        </ButtonLink>
      </div>
    </main>
  );
}
