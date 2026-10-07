import type { ComponentProps } from "react";

interface FieldProps {
  label: string;
  name: string;
  error?: string;
  hint?: string;
  children?: React.ReactNode;
}

/** Label + control + hint/error. Pass `children` for a custom control (e.g. <select>), else renders an <input>. */
export function Field({ label, name, error, hint, children, ...input }: FieldProps & Omit<ComponentProps<"input">, "name">) {
  const describedBy = error ? `${name}-error` : hint ? `${name}-hint` : undefined;
  return (
    <div>
      <label htmlFor={name} className="mb-1.5 block text-sm font-medium text-ink">
        {label}
      </label>
      {children ?? (
        <input
          id={name}
          name={name}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          className={`input ${error ? "border-danger focus:border-danger focus:ring-danger/20" : ""}`}
          {...input}
        />
      )}
      {error ? (
        <p id={`${name}-error`} className="mt-1.5 text-sm text-danger">
          {error}
        </p>
      ) : hint ? (
        <p id={`${name}-hint`} className="mt-1.5 text-sm text-ink-muted">
          {hint}
        </p>
      ) : null}
    </div>
  );
}

export function FormError({ message }: { message?: string }) {
  if (!message) return null;
  return (
    <div role="alert" className="rounded-btn border border-danger/20 bg-danger-soft px-4 py-3 text-sm text-danger">
      {message}
    </div>
  );
}
