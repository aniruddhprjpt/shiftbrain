"use client";

import { useState } from "react";
import { buttonClass } from "@/components/ui/Button";

export function CopyLinkButton({ link, variant = "secondary" }: { link: string; variant?: "primary" | "secondary" }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(link);
    } catch {
      // Older Android browsers / non-secure contexts
      const el = document.createElement("textarea");
      el.value = link;
      el.setAttribute("readonly", "");
      el.style.position = "fixed";
      el.style.opacity = "0";
      document.body.appendChild(el);
      el.select();
      document.execCommand("copy");
      el.remove();
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <button type="button" onClick={copy} className={buttonClass(variant, "min-w-[120px]")} aria-live="polite">
      {copied ? "Copied ✓" : "Copy link"}
    </button>
  );
}
