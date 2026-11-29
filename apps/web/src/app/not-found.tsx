import Link from "next/link";
export default function Page() {
  return (
    <div className="state-card">
      <h1>Page not found</h1>
      <p>The page doesn’t exist, or your account can’t access it.</p>
      <Link href="/reviews" className="button">
        Back to reviews
      </Link>
    </div>
  );
}
