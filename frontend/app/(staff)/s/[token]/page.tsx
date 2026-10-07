import type { Metadata } from "next";
import { ApiError, getPortal, type PortalStaff } from "@/lib/api";

export const metadata: Metadata = { title: "Your shifts", robots: { index: false, follow: false } };

export default async function StaffPortalPage({ params }: { params: { token: string } }) {
  let staff: PortalStaff;
  try {
    staff = await getPortal(params.token);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) {
      return <Message title="This link isn't working" body="It may have been replaced with a new one. Ask your manager to send you your latest link." />;
    }
    if (e instanceof ApiError && e.status === 429) {
      return <Message title="Too many tries" body="Please wait a minute, then refresh this page." />;
    }
    return <Message title="Couldn't load your page" body="Check your signal and refresh the page." />;
  }

  const firstName = staff.name.split(" ")[0];
  return (
    <main className="mx-auto max-w-md px-4 py-8">
      <p className="text-sm font-medium text-ink-muted">{staff.business_name}</p>
      <h1 className="mt-1 text-2xl font-semibold tracking-tight">Hi {firstName} 👋</h1>
      <section className="card mt-6 p-5">
        <h2 className="font-semibold">Availability opens soon</h2>
        <p className="mt-1.5 text-[15px] text-ink-muted">
          You&apos;ll use this page to tell {staff.business_name} which days you can work. Save it to your home screen so it&apos;s always one tap away.
        </p>
      </section>
    </main>
  );
}

function Message({ title, body }: { title: string; body: string }) {
  return (
    <main className="mx-auto max-w-md px-4 py-16 text-center">
      <h1 className="text-xl font-semibold">{title}</h1>
      <p className="mt-2 text-[15px] text-ink-muted">{body}</p>
    </main>
  );
}
