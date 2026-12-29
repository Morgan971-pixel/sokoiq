import Link from "next/link";
import { DISCLAIMER } from "@/lib/ratings";

/** Green header band with page-specific content, then the page body and footer. */
export function Shell({ band, children }: { band: React.ReactNode; children: React.ReactNode }) {
  return (
    <>
      <div className="bg-band text-white">
        <div className="mx-auto max-w-6xl px-5 pb-10 sm:px-8">
          <header className="flex flex-wrap items-center justify-between gap-x-8 gap-y-1 py-5">
            <Link href="/" className="text-xl font-bold">SokoIQ</Link>
            <nav className="flex gap-5 text-sm text-band-soft">
              <Link href="/" className="hover:underline">Ratings</Link>
              <Link href="/how-it-works" className="hover:underline">How it works</Link>
              <Link href="/record" className="hover:underline">History</Link>
            </nav>
          </header>
          {band}
        </div>
      </div>
      <main className="mx-auto max-w-6xl px-5 sm:px-8">{children}</main>
      <footer className="mx-auto max-w-6xl px-5 py-12 text-sm text-muted sm:px-8">{DISCLAIMER}</footer>
    </>
  );
}
