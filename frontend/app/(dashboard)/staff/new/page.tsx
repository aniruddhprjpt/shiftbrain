import Link from "next/link";
import { StaffForm } from "@/components/staff/StaffForm";

export const metadata = { title: "Add team member" };

export default function NewStaffPage() {
  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <Link href="/staff" className="text-sm text-ink-muted transition-colors hover:text-ink">
        ← Team
      </Link>
      <h1 className="text-2xl font-semibold tracking-tight">Add team member</h1>
      <StaffForm />
    </div>
  );
}
