"use client";

import { useEffect } from "react";

/** Opens the browser's print dialog — "Save as PDF" is built into every modern browser. */
export function PrintButton({ auto }: { auto: boolean }) {
  useEffect(() => {
    if (auto) window.print();
  }, [auto]);
  return (
    <button type="button" onClick={() => window.print()} className="rounded-btn bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-hover">
      Print / Save as PDF
    </button>
  );
}
