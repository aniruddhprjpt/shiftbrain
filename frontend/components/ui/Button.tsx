import Link from "next/link";
import type { ComponentProps } from "react";

type Variant = "primary" | "secondary" | "ghost" | "danger";

const styles: Record<Variant, string> = {
  primary: "bg-accent text-white hover:bg-accent-hover",
  secondary: "border border-line bg-white text-ink hover:bg-canvas",
  ghost: "text-ink-muted hover:bg-line/60 hover:text-ink",
  danger: "border border-danger/30 bg-white text-danger hover:bg-danger-soft",
};

export function buttonClass(variant: Variant = "primary", extra = "") {
  return `inline-flex min-h-[44px] items-center justify-center gap-2 rounded-btn px-4 text-[15px] font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${styles[variant]} ${extra}`;
}

export function Button({ variant = "primary", className = "", ...props }: ComponentProps<"button"> & { variant?: Variant }) {
  return <button className={buttonClass(variant, className)} {...props} />;
}

export function ButtonLink({ variant = "primary", className = "", ...props }: ComponentProps<typeof Link> & { variant?: Variant }) {
  return <Link className={buttonClass(variant, className)} {...props} />;
}
