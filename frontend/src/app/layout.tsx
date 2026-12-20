import type { Metadata, Viewport } from "next";
import { IBM_Plex_Mono, IBM_Plex_Sans, Newsreader } from "next/font/google";
import { ApiStatusProvider } from "@/components/providers/ApiStatusProvider";
import "./globals.css";

const newsreader = Newsreader({
  subsets: ["latin"],
  variable: "--font-newsreader",
  display: "swap",
  style: ["normal", "italic"],
});

const plexSans = IBM_Plex_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-plex-sans",
  display: "swap",
});

const plexMono = IBM_Plex_Mono({
  subsets: ["latin"],
  weight: ["400", "500"],
  variable: "--font-plex-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "SpamShield: SMS spam classification that shows its working",
  description:
    "Classify SMS messages as spam or legitimate with a calibrated TF-IDF + LinearSVC model. Message text is never stored.",
  icons: { icon: "/icons/mark.svg" },
};

export const viewport: Viewport = {
  themeColor: "#f3f1ec",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html
      lang="en"
      className={`${newsreader.variable} ${plexSans.variable} ${plexMono.variable}`}
    >
      <body className="min-h-screen bg-paper text-ink">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:bg-ink focus:px-3 focus:py-2 focus:text-sm focus:text-paper"
        >
          Skip to content
        </a>
        <noscript>
          <p className="border-b border-rule bg-thresh-wash px-5 py-3 text-center text-[14px] text-ink">
            The detector needs JavaScript. The model card and evaluation below still work without it.
          </p>
        </noscript>
        <ApiStatusProvider>{children}</ApiStatusProvider>
      </body>
    </html>
  );
}
