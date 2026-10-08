import type { Metadata } from "next";
import Link from "next/link";
import { ContactLine, Entity, LegalPage, Section } from "@/components/layout/LegalPage";
import { BILLING_ENABLED } from "@/lib/site";

export const metadata: Metadata = { title: "Terms of service", description: "The terms for using ShiftBrain." };

export default function TermsPage() {
  return (
    <LegalPage
      title="Terms of service"
      intro="These terms are the agreement between your business and us when you use ShiftBrain. They're written to be read, not skimmed past — if anything's unclear, ask us."
    >
      <Section title="1. Who these terms are between">
        <p>
          &quot;We&quot; means <Entity />. &quot;You&quot; means the business that creates a ShiftBrain account, and the people it lets use that account.
          ShiftBrain is for businesses, not consumers.
        </p>
      </Section>

      <Section title="2. The service">
        <p>
          ShiftBrain lets you collect your staff&apos;s availability, generate and publish rotas, message your team, find cover when someone can&apos;t make a
          shift, and (optionally) forecast busy periods from your sales data.
        </p>
      </Section>

      <Section title="3. Price">
        {BILLING_ENABLED ? (
          <p>
            Paid plans are billed monthly in advance through Stripe at the prices shown on our website. You can cancel at any time; your plan runs to the end of
            the period you&apos;ve paid for. We&apos;ll give at least 30 days&apos; notice of any price change.
          </p>
        ) : (
          <p>
            ShiftBrain is free during early access. We plan to introduce paid plans. We&apos;ll give you at least 30 days&apos; notice before that happens, and
            we&apos;ll never charge you unless you actively choose a paid plan.
          </p>
        )}
      </Section>

      <Section title="4. Your responsibilities">
        <ul className="list-disc space-y-2 pl-5">
          <li>Keep your login details safe and tell us if you think someone else has used your account.</li>
          <li>
            Only add staff you&apos;re entitled to contact about work, with accurate contact details, and tell them you use ShiftBrain (our{" "}
            <Link href="/privacy" className="text-accent hover:underline">
              privacy policy
            </Link>{" "}
            explains what we do with their data).
          </li>
          <li>
            <strong>You remain the employer.</strong> ShiftBrain checks some UK Working Time Regulations limits (48 hours a week, 11 hours&apos; rest), but you are
            responsible for complying with employment law — including working time, breaks, minimum wage, young workers&apos; rules and your contracts. Always
            review a rota before publishing it.
          </li>
          <li>Don&apos;t use ShiftBrain to send messages unrelated to work, to break the law, or to try to disrupt or reverse-engineer the service.</li>
        </ul>
      </Section>

      <Section title="5. Your data">
        <p>
          Your business&apos;s data — rotas, staff details, sales figures — stays yours. We process staff personal data only on your instructions and to provide
          ShiftBrain, as described in our privacy policy. We keep it confidential, protect it with appropriate security, use only the service providers listed
          there, help you respond to requests from your staff, tell you without undue delay about any personal data breach affecting it, and delete it when you
          close your account. These terms act as the data processing agreement between us under UK GDPR Article 28.
        </p>
      </Section>

      <Section title="6. Availability and changes">
        <p>
          We work hard to keep ShiftBrain running, but we can&apos;t promise it will never be interrupted — for example during maintenance, or if a provider such as
          our text-message service has an outage. We may improve or change features; if we remove something you rely on, we&apos;ll tell you in advance.
        </p>
      </Section>

      <Section title="7. Liability">
        <p>
          Nothing in these terms limits liability that can&apos;t legally be limited, such as for death or personal injury caused by negligence, or for fraud.
          Otherwise, we&apos;re not liable for indirect or consequential loss, or for lost profits, and our total liability to you in any 12 months is limited to the
          greater of the fees you paid us in that period and £100.
        </p>
      </Section>

      <Section title="8. Ending the agreement">
        <p>
          You can stop using ShiftBrain and ask us to close your account at any time. We may suspend or close an account that seriously or repeatedly breaks these
          terms, after warning you where it&apos;s reasonable to. When an account closes, we delete its data within 30 days; ask before then if you want a copy.
        </p>
      </Section>

      <Section title="9. Changes to these terms">
        <p>We may update these terms. If a change matters, we&apos;ll email you at least 30 days before it applies.</p>
      </Section>

      <Section title="10. Law">
        <p>These terms are governed by the law of England and Wales, and the courts of England and Wales have jurisdiction.</p>
      </Section>

      <Section title="Contact">
        <p>
          Questions about these terms: <ContactLine />.
        </p>
      </Section>
    </LegalPage>
  );
}
