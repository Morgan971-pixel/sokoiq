import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "SokoIQ: ratings on 10 Nairobi stocks", template: "%s | SokoIQ" },
  description: "Ratings on 10 Nairobi Securities Exchange stocks, with the source behind every number.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="antialiased">{children}</body>
    </html>
  );
}
