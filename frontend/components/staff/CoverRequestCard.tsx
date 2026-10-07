"use client";

import { useState, useTransition } from "react";
import { answerCoverAction } from "@/app/(staff)/s/[token]/actions";
import type { CoverRequest } from "@/lib/api";
import { formatDayFull, formatTime } from "@/lib/format";

/** "Can you cover Tue 13, 2pm–8pm?" — the same as replying YES/NO by text. */
export function CoverRequestCard({ token, request }: { token: string; request: CoverRequest }) {
  const [pending, startTransition] = useTransition();
  const [result, setResult] = useState<{ message?: string; error?: string }>();
  const s = request.shift;

  function answer(a: "yes" | "no") {
    startTransition(async () => setResult(await answerCoverAction(token, request.id, a)));
  }

  return (
    <li className="card border-l-4 border-accent p-4">
      <p className="text-sm font-medium text-accent">Can you cover a shift?</p>
      <p className="mt-1 text-lg font-semibold">
        {formatDayFull(s.date)}, {formatTime(s.start_time)}–{formatTime(s.end_time)}
        {s.role && <span className="font-normal capitalize text-ink-muted"> · {s.role}</span>}
      </p>
      {result ? (
        <p role="status" className={`mt-3 text-[15px] ${result.error ? "text-danger" : "text-ink"}`}>
          {result.error ?? result.message}
        </p>
      ) : (
        <div className="mt-4 grid grid-cols-2 gap-2">
          <button
            type="button"
            disabled={pending}
            onClick={() => answer("yes")}
            className="min-h-[48px] rounded-btn bg-success font-semibold text-white transition-colors hover:bg-success/90 disabled:opacity-60"
          >
            Yes, I&apos;ll do it
          </button>
          <button
            type="button"
            disabled={pending}
            onClick={() => answer("no")}
            className="min-h-[48px] rounded-btn border border-line bg-white font-medium text-ink-muted transition-colors hover:bg-canvas disabled:opacity-60"
          >
            Not this time
          </button>
        </div>
      )}
    </li>
  );
}
