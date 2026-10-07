"use client";

import { useFormStatus } from "react-dom";
import { buttonClass } from "@/components/ui/Button";

/** Submit button that asks before submitting (when `message` is set) and disables while pending. */
export function ConfirmButton({
  message,
  variant,
  className,
  children,
}: {
  message?: string;
  variant?: "primary" | "secondary" | "danger";
  className?: string;
  children: React.ReactNode;
}) {
  const { pending } = useFormStatus();
  return (
    <button
      type="submit"
      disabled={pending}
      onClick={(e) => {
        if (message && !window.confirm(message)) e.preventDefault();
      }}
      className={className ?? buttonClass(variant)}
    >
      {children}
    </button>
  );
}
