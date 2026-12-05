import Link from "next/link";
import { Activity, Box, Layers3, LayoutDashboard } from "lucide-react";
export const dynamic = "force-dynamic";

export default async function Overview() {
  const api =
    process.env.INTERNAL_API_URL ||
    process.env.NEXT_PUBLIC_API_URL ||
    "http://localhost:8000/api/v1";
  let status = "Unavailable",
    database = "Unknown";
  try {
    const response = await fetch(api + "/health", {
      cache: "no-store",
      signal: AbortSignal.timeout(4500),
    });
    const result = await response.json();
    if (response.ok && result.status === "ready") status = "Ready";
    database = result.database === "connected" ? "Connected" : "Disconnected";
  } catch {
    /* A transport failure has no database observation. */
  }

  return (
    <div className="shell">
      <aside>
        <strong className="brand">
          <Layers3 /> nexus.
        </strong>
        <div className="workspace">
          <Box size={18} /> Acme Industries
        </div>
        <nav>
          <Link aria-current="page" href="/">
            <LayoutDashboard size={16} />
            Overview
          </Link>
        </nav>
      </aside>
      <main>
        <header>
          Workspace <span>/</span> Overview <b>Sandbox</b>
        </header>
        <section>
          <h1>Workspace overview</h1>
          <p>
            Service readiness for the Acme Industries demonstration environment.
          </p>
          <article>
            <h2>
              <Activity size={17} /> System health
            </h2>
            <table>
              <thead>
                <tr>
                  <th>Service</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>Analyzer API</td>
                  <td>{status}</td>
                </tr>
                <tr>
                  <td>PostgreSQL</td>
                  <td>{database}</td>
                </tr>
              </tbody>
            </table>
            <footer>
              <form action="/" method="get">
                <button type="submit">Refresh status</button>
              </form>
            </footer>
          </article>
        </section>
      </main>
    </div>
  );
}
