import { Archivo } from "next/font/google";

const archivo = Archivo({ subsets: ["latin"] });

export default function SiteLayout({ children }: { children: React.ReactNode }) {
  return <div className={`${archivo.className} min-h-screen bg-mist leading-relaxed text-ink`}>{children}</div>;
}
