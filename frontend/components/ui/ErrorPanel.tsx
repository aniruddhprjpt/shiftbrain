"use client";

import { useEffect } from "react";

/** Shown by error boundaries. Production errors are scrubbed by Next.js, so the message is always generic. */
export function ErrorPanel({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);
  return (
    <div className="mx-auto flex max-w-md flex-col items-center px-4 py-20 text-center">
      <h1 className="text-xl font-semibold">Something went wrong</h1>
      <p className="mt-2 text-[15px] text-ink-muted">
        We couldn&apos;t load this page. It&apos;s usually a blip — check your connection and try again.
      </p>
      <button
        type="button"
        onClick={reset}
        className="mt-6 rounded-btn bg-accent px-4 py-2.5 text-[15px] font-medium text-white transition-colors hover:bg-accent-hover"
      >
        Try again
      </button>
      {error.digest && <p className="mt-6 text-xs text-ink-faint">Reference: {error.digest}</p>}
    </div>
  );
}
