type RouteContext = { params: Promise<{ path: string[] }> };

const allowed = (path: string[]) => {
  const joined = path.join("/");
  return joined === "bootstrap" || joined === "chat/stream" || joined.startsWith("api/v1/");
};

async function proxy(request: Request, context: RouteContext) {
  const { path } = await context.params;
  if (!allowed(path) || path.some((segment) => segment === ".." || segment.includes("\\"))) {
    return Response.json({ detail: "Backend route is not available through this proxy." }, { status: 404 });
  }

  const backendBase = process.env.PILOT_BACKEND_URL ?? "http://127.0.0.1:8000";
  const destination = new URL(path.map(encodeURIComponent).join("/"), backendBase.replace(/\/$/, "") + "/");
  destination.search = new URL(request.url).search;

  const headers = new Headers();
  for (const name of ["accept", "content-type", "authorization", "idempotency-key"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }

  // The local development credential stays on the Next.js server and is never sent to the browser.
  if (process.env.NODE_ENV !== "production" && ["dev", "test"].includes(process.env.NEXT_PUBLIC_APP_ENV ?? "dev")) {
    if (process.env.PILOT_DEV_TOKEN) headers.set("X-Dev-Token", process.env.PILOT_DEV_TOKEN);
    if (process.env.PILOT_DEV_USER_ID) headers.set("X-Dev-User", process.env.PILOT_DEV_USER_ID);
    if (process.env.PILOT_DEV_ROLE) headers.set("X-Dev-Role", process.env.PILOT_DEV_ROLE);
  }

  try {
    const body = request.method === "GET" || request.method === "HEAD" ? undefined : await request.arrayBuffer();
    const response = await fetch(destination, {
      method: request.method,
      headers,
      body,
      cache: "no-store",
      signal: request.signal,
    });
    const responseHeaders = new Headers();
    for (const name of ["content-type", "cache-control", "x-accel-buffering", "retry-after"]) {
      const value = response.headers.get(name);
      if (value) responseHeaders.set(name, value);
    }
    if (response.headers.get("content-type")?.includes("text/event-stream")) {
      responseHeaders.set("cache-control", "no-cache, no-transform");
      responseHeaders.set("x-accel-buffering", "no");
    }
    return new Response(response.body, { status: response.status, headers: responseHeaders });
  } catch {
    return Response.json({ detail: "Pilot backend is not reachable. Start the backend service and retry." }, { status: 502 });
  }
}

export const GET = proxy;
export const POST = proxy;
export const PATCH = proxy;
export const DELETE = proxy;
