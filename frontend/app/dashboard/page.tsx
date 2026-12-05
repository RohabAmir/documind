"use client";

import { useEffect, useState } from "react";
import { createApiClient, type Organization } from "@/lib/api";

const api = createApiClient();

export default function Dashboard() {
  const [orgs, setOrgs] = useState<Organization[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listOrganizations()
      .then((page) => setOrgs(page.items))
      .catch((e: Error) => setError(e.message));
  }, []);

  return (
    <main className="container">
      <h1>Organizations</h1>
      {error && <p className="card">Could not reach the API: {error}</p>}
      {!orgs && !error && <p className="muted">Loading…</p>}
      {orgs?.length === 0 && <p className="muted">No organizations yet.</p>}
      {orgs?.map((org) => (
        <div className="card" key={org.id}>
          <strong>{org.name}</strong> <span className="muted">/{org.slug}</span>
        </div>
      ))}
    </main>
  );
}
