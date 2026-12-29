import Link from "next/link";
import { Shell } from "@/components/site/Shell";

export default function NotFound() {
  return (
    <Shell band={<h1 className="mt-6 text-3xl font-bold sm:text-5xl">No rating for that company</h1>}>
      <p className="mt-8"><Link href="/" className="text-buy underline">See all ratings</Link>.</p>
    </Shell>
  );
}
