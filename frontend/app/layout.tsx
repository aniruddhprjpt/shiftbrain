import type { Metadata, Viewport } from "next";
import { Inter } from "next/font/google";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter", display: "swap" });

export const metadata: Metadata = {
  title: { default: "ShiftBrain", template: "%s · ShiftBrain" },
  description: "AI staff scheduling for small businesses.",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: "#FAFAFA" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-GB" className={inter.variable}>
      <body>{children}</body>
    </html>
  );
}
