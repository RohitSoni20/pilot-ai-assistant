import { config } from "@/lib/config";
export type StreamTelemetry={session_id:string;account_id:string;ttft_ms:number;duration_ms:number;input_tokens:number;error?:string};
export function trackStream(event:StreamTelemetry){if(config.appEnv!=="prod")console.info("[Pilot telemetry]",event);/* Wire Application Insights after provisioning. */}
export function monotonicNow(){return globalThis.performance.now();}
export function createLocalId(prefix:string){return prefix+"-"+globalThis.crypto.randomUUID();}
