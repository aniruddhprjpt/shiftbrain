import Link from "next/link";

export default function NotFound() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center px-4 text-center">
      <p className="text-sm font-semibold text-accent">404</p>
      <h1 className="mt-2 text-2xl font-semibold">We couldn&apos;t find that page</h1>
      <p className="mt-2 max-w-sm text-[15px] text-ink-muted">It may have moved, or the link may be out of date.</p>
      <Link href="/" className="mt-6 rounded-btn bg-accent px-4 py-2.5 text-[15px] font-medium text-white transition-colors hover:bg-accent-hover">
        Go to ShiftBrain
      </Link>
    </main>
  );
}
