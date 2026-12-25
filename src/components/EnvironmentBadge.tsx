import { config } from "@/lib/config";
export default function EnvironmentBadge(){if(config.appEnv==="prod")return null;const labels={dev:"DEV",test:"TEST",uat:"UAT"} as const;return <span className="env-badge">{labels[config.appEnv]}</span>;}
