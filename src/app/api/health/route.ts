export async function GET() {
  try {
    const base = process.env.PILOT_BACKEND_URL ?? "http://127.0.0.1:8000";
    const response = await fetch(new URL("/api/v1/health", base), { cache: "no-store", signal: AbortSignal.timeout(1800) });
    const backend = await response.json().catch(() => ({})) as { status?: string };
    return Response.json({ status: response.ok ? "ok" : "degraded", app: "pilot", backend: backend.status ?? "unknown", timestamp: new Date().toISOString() }, { status: response.ok ? 200 : 503 });
  } catch {
    return Response.json({ status: "offline", app: "pilot", backend: "offline", timestamp: new Date().toISOString() }, { status: 503 });
  }
}
