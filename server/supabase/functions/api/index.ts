// Supabase Edge Function entry (Deno). All logic lives in ../_shared/app.ts.
// Deployed with verify_jwt = false (see supabase/config.toml): webhooks carry
// no user JWT, and the user routes check the token themselves.

import { createHandler } from "../_shared/app.ts";
import { loadConfig, pickServiceKey } from "../_shared/config.ts";
import { SupabaseRepo, supabaseAuth } from "../_shared/repo.ts";

const env = (name: string) => Deno.env.get(name);
const supabaseUrl = env("SUPABASE_URL") ?? "";
const serviceKey = pickServiceKey(env("SUPABASE_SECRET_KEYS"), env("SUPABASE_SERVICE_ROLE_KEY"));
if (!supabaseUrl || !serviceKey) throw new Error("SUPABASE_URL / service key missing");

Deno.serve(createHandler({
  config: loadConfig(env),
  repo: new SupabaseRepo(supabaseUrl, serviceKey),
  auth: supabaseAuth(supabaseUrl, serviceKey),
  fetch,
  now: () => Date.now(),
  log: (msg) => console.error(`[chotto-license] ${msg}`),
}));
