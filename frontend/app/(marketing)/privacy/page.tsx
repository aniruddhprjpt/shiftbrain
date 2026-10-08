import type { Metadata } from "next";
import Link from "next/link";
import { ContactLine, Entity, LegalPage, Section } from "@/components/layout/LegalPage";

export const metadata: Metadata = { title: "Privacy policy", description: "What personal data ShiftBrain holds, why, and your rights." };

const PROVIDERS = [
  ["Vercel", "Hosts the ShiftBrain website"],
  ["Render", "Hosts our servers and database (EU region)"],
  ["Twilio", "Sends and receives text and WhatsApp messages"],
  ["Our email provider", "Sends emails (rotas, reminders, account emails)"],
];

export default function PrivacyPolicyPage() {
  return (
    <LegalPage
      title="Privacy policy"
      intro="ShiftBrain helps small businesses build staff rotas. This page explains what personal data we hold, why, who we share it with, and your rights under UK data protection law (UK GDPR and the Data Protection Act 2018)."
    >
      <Section title="Who we are">
        <p>
          ShiftBrain is run by <Entity />. You can contact us about anything on this page at <ContactLine />.
        </p>
      </Section>

      <Section title="Two kinds of people, two roles">
        <ul className="list-disc space-y-2 pl-5">
          <li>
            <strong>Business owners and managers</strong> who sign up. For your account details we are the <em>controller</em>.
          </li>
          <li>
            <strong>Staff</strong> added by a business. The business decides what to record and why, so the business is the <em>controller</em> and we are its{" "}
            <em>processor</em> — we only use staff data to provide ShiftBrain to that business. If you&apos;re a staff member, your employer is your first point
            of contact; we&apos;ll help them respond.
          </li>
        </ul>
      </Section>

      <Section title="What we collect">
        <p className="font-medium">Business owners and managers</p>
        <ul className="list-disc space-y-1 pl-5">
          <li>Name of the business, business type, your email address, password (stored only as a secure hash) and, optionally, your mobile number.</li>
          <li>Shift patterns, rotas, sales figures you upload, and settings.</li>
        </ul>
        <p className="font-medium">Staff</p>
        <ul className="list-disc space-y-1 pl-5">
          <li>Name, mobile number and/or email, roles, hourly rate, hour limit and experience level (entered by the business).</li>
          <li>Availability, time-off requests and their reasons, shifts worked, and replies to cover requests.</li>
          <li>If you can&apos;t make a shift, any reason you choose to give. This is optional — please don&apos;t include medical details.</li>
        </ul>
        <p className="font-medium">Messages and technical data</p>
        <ul className="list-disc space-y-1 pl-5">
          <li>A log of texts and emails we send (recipient, content, delivery status) and texts sent to our number.</li>
          <li>Standard server logs (IP address, browser, time of request) kept for security and troubleshooting.</li>
        </ul>
      </Section>

      <Section title="Why we use it (lawful basis)">
        <ul className="list-disc space-y-1 pl-5">
          <li>
            <strong>To provide the service</strong> to businesses that sign up — performance of our contract with them.
          </li>
          <li>
            <strong>To process staff data</strong> on a business&apos;s instructions — the business relies on its own lawful basis, typically its legitimate
            interest in organising its workforce, or the employment contract.
          </li>
          <li>
            <strong>To keep ShiftBrain secure</strong> and prevent abuse (rate limits, logs) — our legitimate interests.
          </li>
          <li>
            <strong>To meet legal obligations</strong>, such as keeping records we&apos;re required to keep.
          </li>
        </ul>
        <p>We don&apos;t sell personal data, use it for advertising, or make decisions about people with legal or similarly significant effects without a human: rotas suggested by ShiftBrain are always reviewed and published by the business.</p>
      </Section>

      <Section title="Who we share it with">
        <p>Only the service providers we need to run ShiftBrain:</p>
        <ul className="list-disc space-y-1 pl-5">
          {PROVIDERS.map(([name, role]) => (
            <li key={name}>
              <strong>{name}</strong> — {role}
            </li>
          ))}
        </ul>
        <p>
          Some of these providers may process data outside the UK. Where they do, we rely on safeguards recognised under UK law, such as UK adequacy
          regulations or the International Data Transfer Addendum.
        </p>
      </Section>

      <Section title="How long we keep it">
        <ul className="list-disc space-y-1 pl-5">
          <li>Account, team and rota data: for as long as the business has an account. When a business closes its account, we delete it within 30 days.</li>
          <li>Staff removed by a business are kept as &quot;former staff&quot; so past rotas stay accurate, until the business deletes its account or asks us to remove them.</li>
          <li>Sales data: until the business removes it (there&apos;s a button for this) or closes its account.</li>
          <li>Server logs: up to 30 days.</li>
        </ul>
      </Section>

      <Section title="Your rights">
        <p>
          You can ask to access, correct or delete your personal data, to restrict or object to how we use it, and to receive it in a portable format. Contact us
          at <ContactLine />. If you&apos;re a staff member, you can also ask your employer. Texting <strong>STOP</strong> to our number stops all text messages
          to you; texting <strong>START</strong> turns them back on.
        </p>
        <p>
          If you&apos;re unhappy with how we&apos;ve handled your data, you can complain to the Information Commissioner&apos;s Office at{" "}
          <a href="https://ico.org.uk" className="text-accent hover:underline" rel="noopener">
            ico.org.uk
          </a>
          . We&apos;d appreciate the chance to help first.
        </p>
      </Section>

      <Section title="Security">
        <p>
          Data is encrypted in transit (HTTPS). Passwords are stored as one-way hashes. Staff links are long random codes that can be replaced at any time.
          Access to our systems is limited to people who need it.
        </p>
      </Section>

      <Section title="Cookies">
        <p>
          We only use cookies that keep you logged in. See our{" "}
          <Link href="/cookies" className="text-accent hover:underline">
            cookie policy
          </Link>
          .
        </p>
      </Section>

      <Section title="Changes">
        <p>If we change this policy in a way that matters, we&apos;ll tell business owners by email before it takes effect.</p>
      </Section>
    </LegalPage>
  );
}
