import Link from "next/link";
import { CONTACT_EMAIL, LEGAL_ENTITY } from "@/lib/site";

export const LAST_UPDATED = "8 October 2026";

/** Long-form legal text: readable measure, calm typography, links back to the site. */
export function LegalPage({ title, intro, children }: { title: string; intro: string; children: React.ReactNode }) {
  return (
    <div className="min-h-screen bg-canvas">
      <header className="mx-auto flex max-w-3xl items-center justify-between px-4 py-5 sm:px-6">
        <Link href="/" className="text-lg font-bold text-accent">
          ShiftBrain
        </Link>
        <nav className="flex gap-4 text-sm text-ink-muted">
          <Link href="/privacy" className="hover:text-ink">
            Privacy
          </Link>
          <Link href="/cookies" className="hover:text-ink">
            Cookies
          </Link>
          <Link href="/terms" className="hover:text-ink">
            Terms
          </Link>
        </nav>
      </header>
      <main className="mx-auto max-w-3xl px-4 pb-20 sm:px-6">
        <article className="card p-6 sm:p-10">
          <h1 className="text-3xl font-bold tracking-tight">{title}</h1>
          <p className="mt-2 text-sm text-ink-muted">Last updated {LAST_UPDATED}</p>
          <p className="mt-6 text-[17px] leading-relaxed text-ink-muted">{intro}</p>
          <div className="legal mt-8 space-y-8 text-[15px] leading-relaxed">{children}</div>
        </article>
      </main>
    </div>
  );
}

export function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-3">
      <h2 className="text-lg font-semibold">{title}</h2>
      {children}
    </section>
  );
}

/** "Contact us at …" — shows the configured address, or makes the gap obvious rather than inventing one. */
export function ContactLine() {
  return CONTACT_EMAIL ? (
    <a href={`mailto:${CONTACT_EMAIL}`} className="text-accent hover:underline">
      {CONTACT_EMAIL}
    </a>
  ) : (
    <span className="rounded bg-warning-soft px-1.5 text-[#B45309]">[contact email to be added]</span>
  );
}

export const Entity = () => <>{LEGAL_ENTITY}</>;
