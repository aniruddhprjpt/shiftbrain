import Link from "next/link";
import { notFound } from "next/navigation";
import { AvailabilityForm } from "@/components/staff/AvailabilityForm";
import { ApiError, getStaff, getStaffAvailability } from "@/lib/api";
import { saveStaffAvailabilityAction } from "../../actions";

export const metadata = { title: "Edit availability" };

export default async function EditStaffAvailabilityPage({ params, searchParams }: { params: { staffId: string }; searchParams: { week?: string } }) {
  const id = Number(params.staffId);
  if (!Number.isInteger(id) || id <= 0) notFound();

  let data;
  try {
    data = await Promise.all([getStaff(id), getStaffAvailability(id, searchParams.week)]);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }
  const [staff, week] = data;
  const firstName = staff.name.split(" ")[0] ?? staff.name;

  return (
    <div className="mx-auto max-w-xl space-y-6">
      <Link href={`/availability?week=${week.week_start}`} className="text-sm text-ink-muted transition-colors hover:text-ink">
        ← Availability
      </Link>
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{staff.name}</h1>
        <p className="mt-1 text-[15px] text-ink-muted">Change availability on {firstName}&apos;s behalf — e.g. after they text you.</p>
      </div>
      <AvailabilityForm key={week.week_start} data={week} firstName={firstName} audience="owner" save={saveStaffAvailabilityAction.bind(null, id)} />
    </div>
  );
}
