"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

const KEY = "sb_cookie_notice";

/** Informational only: we use strictly necessary cookies, which don't need consent under PECR. */
export function CookieNotice() {
  const [show, setShow] = useState(false);

  useEffect(() => {
    try {
      setShow(localStorage.getItem(KEY) !== "dismissed");
    } catch {
      setShow(true); // storage blocked: show it, dismissal just won't persist
    }
  }, []);

  if (!show) return null;
  return (
    <div role="region" aria-label="Cookie notice" className="fixed inset-x-0 bottom-0 z-30 p-3 sm:p-4">
      <div className="card mx-auto flex max-w-2xl flex-col gap-3 p-4 text-sm sm:flex-row sm:items-center sm:justify-between">
        <p className="text-ink-muted">
          We only use essential cookies to keep you logged in — no tracking or ads.{" "}
          <Link href="/cookies" className="text-accent hover:underline">
            Cookie policy
          </Link>
        </p>
        <button
          type="button"
          onClick={() => {
            try {
              localStorage.setItem(KEY, "dismissed");
            } catch {}
            setShow(false);
          }}
          className="shrink-0 rounded-btn bg-ink px-4 py-2 font-medium text-white transition-colors hover:bg-ink/90"
        >
          OK
        </button>
      </div>
    </div>
  );
}
