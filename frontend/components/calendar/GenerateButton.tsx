"use client";

import { useFormState, useFormStatus } from "react-dom";
import { generateAction, type ActionState } from "@/app/(dashboard)/schedule/actions";
import { buttonClass } from "@/components/ui/Button";

function Submit({ regenerate, large }: { regenerate: boolean; large?: boolean }) {
  const { pending } = useFormStatus();
  return (
    <button
      type="submit"
      disabled={pending}
      onClick={(e) => {
        if (regenerate && !window.confirm("Rebuild this week's rota? Shifts you changed by hand (✎) are kept.")) e.preventDefault();
      }}
      className={buttonClass(regenerate ? "secondary" : "primary", large ? "min-h-[52px] px-6 text-base" : "")}
    >
      {pending ? "Building your rota…" : regenerate ? "Regenerate" : "✦ Generate schedule"}
    </button>
  );
}

export function GenerateButton({ week, regenerate = false, large }: { week: string; regenerate?: boolean; large?: boolean }) {
  const [state, action] = useFormState<ActionState, FormData>(generateAction.bind(null, week), {});
  return (
    <form action={action} className="flex flex-col items-end gap-1">
      <Submit regenerate={regenerate} large={large} />
      {state.error && (
        <p role="alert" className="text-sm text-danger">
          {state.error}
        </p>
      )}
    </form>
  );
}
