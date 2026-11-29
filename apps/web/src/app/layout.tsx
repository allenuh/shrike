import type { Metadata, Viewport } from "next";
import { GeistMono } from "geist/font/mono";
import { GeistSans } from "geist/font/sans";
import { Suspense } from "react";
import { Shell } from "@/components/shell";
import { Loading } from "@/components/ui";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Shrike · Review intelligence", template: "%s · Shrike" },
  description:
    "A considered workspace for AI-assisted code reviews, findings, and repository activity.",
  robots: { index: false, follow: false },
};
export const viewport: Viewport = {
  colorScheme: "dark",
  themeColor: "#151912",
};
export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={`${GeistSans.variable} ${GeistMono.variable}`}>
      <body>
        <Suspense fallback={<Loading />}>
          <Shell>{children}</Shell>
        </Suspense>
      </body>
    </html>
  );
}
