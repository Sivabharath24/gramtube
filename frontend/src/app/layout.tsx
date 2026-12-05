import type { Metadata } from "next";
import { JetBrains_Mono, Space_Grotesk } from "next/font/google";
import "./globals.css";
import { ThemeProvider } from "@/components/ThemeProvider";
import { Navbar } from "@/components/Navbar";
import { PageTransition } from "@/components/PageTransition";
import { ReceiptEdge } from "@/components/ReceiptEdge";

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
});

const spaceGrotesk = Space_Grotesk({
  subsets: ["latin"],
  weight: ["600", "700"],
  variable: "--font-grotesk",
});

export const metadata: Metadata = {
  title: "gramtube — media receipt",
  description:
    "Simple, calm, ad-free YouTube and Instagram downloader styled like a printed receipt.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body
        className={`${jetbrainsMono.variable} ${spaceGrotesk.variable} min-h-screen antialiased`}
      >
        <ThemeProvider>
          <div className="paper-grain" aria-hidden="true" />
          <div className="mx-auto min-h-screen w-full max-w-[640px] px-3 py-6 sm:px-4 sm:py-10">
            <ReceiptEdge position="top" />
            <div className="bg-[var(--paper)] px-4 py-6 sm:px-7 sm:py-8 border-x border-[var(--border-soft)]">
              <Navbar />
              <main className="py-7">
                <PageTransition>{children}</PageTransition>
              </main>
            </div>
            <ReceiptEdge position="bottom" />
          </div>
        </ThemeProvider>
      </body>
    </html>
  );
}
