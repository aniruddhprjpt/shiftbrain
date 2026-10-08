import { CookieNotice } from "@/components/layout/CookieNotice";

export default function MarketingLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      {children}
      <CookieNotice />
    </>
  );
}
