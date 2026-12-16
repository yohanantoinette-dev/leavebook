import Link from "next/link";

export default function NotFound() {
  return (
    <main className="page">
      <title>Page not found | Leavebook</title>
      <h1>This page does not exist</h1>
      <p><Link href="/">Go to your leave</Link></p>
    </main>
  );
}
