import Link from "next/link";

export default function Home() {
  return (
    <main className="container">
      <h1>DocuMind</h1>
      <p className="muted">
        Upload your team&apos;s documents and ask questions in plain English. Answers come with
        citations back to the source.
      </p>
      <Link className="button" href="/dashboard">
        Open dashboard
      </Link>
    </main>
  );
}
