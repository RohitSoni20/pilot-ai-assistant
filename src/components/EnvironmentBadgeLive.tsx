"use client";

import { useEffect, useState } from "react";
import { config } from "@/lib/config";

export default function EnvironmentBadgeLive() {
  const [backend, setBackend] = useState<"checking" | "online" | "offline">(config.apiMode === "live" ? "checking" : "offline");
  useEffect(() => {
    if (config.apiMode !== "live") return;
    let alive = true;
    async function ping() {
      try {
        const response = await fetch("/api/health", { cache: "no-store" });
        if (alive) setBackend(response.ok ? "online" : "offline");
      } catch { if (alive) setBackend("offline"); }
    }
    void ping();
    const timer = window.setInterval(() => void ping(), 15000);
    return () => { alive = false; window.clearInterval(timer); };
  }, []);

  if (config.appEnv === "prod") return null;
  const labels = { dev: "DEV", test: "TEST", uat: "UAT" } as const;
  return <span className="env-badge" title={backend === "online" ? "Backend connected" : backend === "offline" ? "Backend unavailable" : "Checking backend"}>{labels[config.appEnv]} · API {backend === "online" ? "connected" : backend === "offline" ? "offline" : "checking"}</span>;
}
