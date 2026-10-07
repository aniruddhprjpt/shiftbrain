import Link from "next/link";
import { notFound } from "next/navigation";
import { CopyLinkButton } from "@/components/staff/CopyLinkButton";
import { ConfirmButton } from "@/components/staff/ConfirmButton";
import { StaffForm } from "@/components/staff/StaffForm";
import { ApiError, getStaff, type StaffMember } from "@/lib/api";
import { regenerateLinkAction, setStaffActiveAction } from "../../actions";

export const metadata = { title: "Team member" };

export default async function StaffDetailPage({ params, searchParams }: { params: { id: string }; searchParams: { created?: string } }) {
  const id = Number(params.id);
  if (!Number.isInteger(id) || id <= 0) notFound();

  let staff: StaffMember;
  try {
    staff = await getStaff(id);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }
  const firstName = staff.name.split(" ")[0];

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <Link href="/staff" className="text-sm text-ink-muted transition-colors hover:text-ink">
        ← Team
      </Link>
      <h1 className="text-2xl font-semibold tracking-tight">{staff.name}</h1>

      {staff.is_active && (
        <section className={`card space-y-4 p-6 ${searchParams.created === "1" ? "ring-2 ring-accent" : ""}`}>
          <div>
            <h2 className="font-semibold">{searchParams.created === "1" ? `${firstName} is on the team. Send them their link.` : `${firstName}'s personal link`}</h2>
            <p className="mt-1 text-[15px] text-ink-muted">
              {firstName} uses this to send availability and tell you if they can&apos;t make a shift. No app or password. Keep it private — anyone with the link can act as {firstName}.
            </p>
          </div>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
            <code className="min-w-0 flex-1 truncate rounded-input bg-canvas px-3 py-2.5 text-sm text-ink-muted ring-1 ring-line">{staff.magic_link}</code>
            <CopyLinkButton link={staff.magic_link} variant={searchParams.created === "1" ? "primary" : "secondary"} />
          </div>
          <form action={regenerateLinkAction.bind(null, staff.id)}>
            <ConfirmButton message={`Make a new link for ${firstName}? Their current link will stop working straight away.`} className="text-sm text-ink-muted underline-offset-2 transition-colors hover:text-ink hover:underline">
              Link shared with the wrong person? Make a new one
            </ConfirmButton>
          </form>
        </section>
      )}

      <StaffForm staff={staff} />

      <section className="card flex flex-col gap-4 p-6 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="font-semibold">{staff.is_active ? "Remove from rota" : "Bring back to the team"}</h2>
          <p className="mt-1 text-[15px] text-ink-muted">
            {staff.is_active ? "They won't be scheduled and their link stops working. Past shifts are kept." : "They'll be schedulable again and their link will work."}
          </p>
        </div>
        <form action={setStaffActiveAction.bind(null, staff.id, !staff.is_active)}>
          {staff.is_active ? (
            <ConfirmButton message={`Remove ${staff.name} from the rota?`} variant="danger">
              Remove
            </ConfirmButton>
          ) : (
            <ConfirmButton variant="secondary">Reactivate</ConfirmButton>
          )}
        </form>
      </section>
    </div>
  );
}
