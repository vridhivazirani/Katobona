import type { Metadata, Viewport } from "next";
import { Inter, Newsreader, Noto_Sans_JP } from "next/font/google";
import "./globals.css";
import { AuthProvider } from "@/context/AuthContext";

const inter = Inter({ subsets: ["latin"], variable: "--font-sans" });
const newsreader = Newsreader({ subsets: ["latin"], variable: "--font-serif" });
const notoJp = Noto_Sans_JP({ subsets: ["latin"], weight: ["400", "500", "700"], variable: "--font-jp" });

export const metadata: Metadata = {
  title: "Kotoba AI — Personal Japanese Teacher (GENKI I & JLPT N4)",
  description:
    "Intelligent Japanese language learning platform anchored in GENKI I Third Edition and the JLPT N4 Kanji Studio.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: "#FAF7F2",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${inter.variable} ${newsreader.variable} ${notoJp.variable}`}>
      <body>
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
