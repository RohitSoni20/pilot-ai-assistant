import { z } from "zod";

const schema = z.object({
  appEnv: z.enum(["dev", "test", "uat", "prod"]).default("dev"),
  apiBaseUrl: z.string().startsWith("/").default("/api/backend"),
  apiMode: z.enum(["mock", "live"]).default("live"),
  tokenBudgetLimit: z.coerce.number().int().positive().default(8000),
  authProvider: z.enum(["none", "entra_id"]).default("none"),
  appInsightsConnectionString: z.string().default("")
});

const result = schema.safeParse({
  appEnv: process.env.NEXT_PUBLIC_APP_ENV,
  apiBaseUrl: process.env.NEXT_PUBLIC_API_BASE_URL || "/api/backend",
  apiMode: process.env.NEXT_PUBLIC_API_MODE || "live",
  tokenBudgetLimit: process.env.NEXT_PUBLIC_TOKEN_BUDGET_LIMIT || "8000",
  authProvider: process.env.NEXT_PUBLIC_AUTH_PROVIDER || "none",
  appInsightsConnectionString: process.env.NEXT_PUBLIC_APPINSIGHTS_CONNECTION_STRING || ""
});

if (!result.success) throw new Error("Invalid Pilot config: " + result.error.message);
export const config = result.data;
