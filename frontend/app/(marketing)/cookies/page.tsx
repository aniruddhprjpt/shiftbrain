import type { Metadata } from "next";
import Link from "next/link";
import { ContactLine, LegalPage, Section } from "@/components/layout/LegalPage";

export const metadata: Metadata = { title: "Cookie policy", description: "The cookies ShiftBrain uses, and why." };

const COOKIES = [
  {
    name: "sb_access",
    purpose: "Keeps you logged in to your ShiftBrain account.",
    duration: "30 minutes",
    type: "Strictly necessary",
  },
  {
    name: "sb_refresh",
    purpose: "Renews your login so you aren't signed out every 30 minutes.",
    duration: "14 days, or until you log out",
    type: "Strictly necessary",
  },
];

export default function CookiePolicyPage() {
  return (
    <LegalPage
      title="Cookie policy"
      intro="Short version: ShiftBrain only uses the cookies it needs to keep business owners logged in. No advertising cookies, no analytics, no tracking across other websites."
    >
      <Section title="What cookies are">
        <p>
          Cookies are small text files a website stores in your browser. Some are needed for a site to work at all; others are used for analytics or
          advertising. ShiftBrain only uses the first kind.
        </p>
      </Section>

      <Section title="Cookies we set">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[520px] border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-line text-ink-muted">
                <th scope="col" className="py-2 pr-4 font-medium">
                  Name
                </th>
                <th scope="col" className="py-2 pr-4 font-medium">
                  What it does
                </th>
                <th scope="col" className="py-2 pr-4 font-medium">
                  How long
                </th>
                <th scope="col" className="py-2 font-medium">
                  Type
                </th>
              </tr>
            </thead>
            <tbody>
              {COOKIES.map((c) => (
                <tr key={c.name} className="border-b border-line last:border-0 align-top">
                  <td className="py-3 pr-4 font-mono text-xs">{c.name}</td>
                  <td className="py-3 pr-4">{c.purpose}</td>
                  <td className="py-3 pr-4">{c.duration}</td>
                  <td className="py-3">{c.type}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          Both are only set after you log in or sign up, can&apos;t be read by JavaScript on the page (they&apos;re <em>HttpOnly</em>), and are sent only to
          ShiftBrain.
        </p>
        <p>
          We also remember that you&apos;ve dismissed our cookie notice, using your browser&apos;s local storage (<code className="text-xs">sb_cookie_notice</code>
          ). That stays on your device and is never sent to us.
        </p>
      </Section>

      <Section title="Staff links">
        <p>
          If your employer uses ShiftBrain, the private link they send you (to share availability or pick up shifts) doesn&apos;t set any cookies.
        </p>
      </Section>

      <Section title="Why we don't ask for consent">
        <p>
          Under the UK&apos;s Privacy and Electronic Communications Regulations (PECR), cookies that are strictly necessary for a service you&apos;ve asked for —
          like staying logged in — don&apos;t need consent. If we ever add optional cookies (for example, analytics), we&apos;ll ask first and update this page.
        </p>
      </Section>

      <Section title="Controlling cookies">
        <p>
          You can block or delete cookies in your browser settings. If you block ShiftBrain&apos;s cookies you won&apos;t be able to stay logged in to the owner
          dashboard; the rest of the site still works.
        </p>
      </Section>

      <Section title="Questions">
        <p>
          Contact us at <ContactLine />. See also our{" "}
          <Link href="/privacy" className="text-accent hover:underline">
            privacy policy
          </Link>
          .
        </p>
      </Section>
    </LegalPage>
  );
}
