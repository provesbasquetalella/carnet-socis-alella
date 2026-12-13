// Edge Function "verificar": comprova un token de QR i retorna les dades mínimes.
// Secrets: CLAU_SECRETA=sb_secret_...  i  ALLOWED_ORIGIN = un o diversos orígens separats per comes
//   p. ex.  https://provesbasquetalella.github.io           (producció)
//           https://provesbasquetalella.github.io,http://localhost:8000     (producció + proves en local)
import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const ORIGINS = (Deno.env.get("ALLOWED_ORIGIN") ?? "*").split(",").map((s: string) => s.trim()).filter(Boolean);
const ANY = ORIGINS.includes("*");
const MAX_BODY = 1024;

function cors(origin: string | null) {
  const allow = ANY ? "*" : (origin && ORIGINS.includes(origin) ? origin : ORIGINS[0]);
  return {
    "Access-Control-Allow-Origin": allow,
    "Access-Control-Allow-Headers": "content-type, apikey, authorization, x-client-info",
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Vary": "Origin",
  };
}

const json = (body: unknown, status = 200, origin: string | null = null) =>
  new Response(JSON.stringify(body), {
    status,
    headers: {
      ...cors(origin),
      "Content-Type": "application/json",
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff",
      "Referrer-Policy": "no-referrer",
    },
  });

// IP del client per al límit d'intents. Es prefereix la capçalera que posa el proxy (no falsificable pel client).
function clientIp(req: Request) {
  const cf = req.headers.get("cf-connecting-ip");
  if (cf) return cf.trim().slice(0, 64);
  const xff = (req.headers.get("x-forwarded-for") ?? "").split(",").map((s: string) => s.trim()).filter(Boolean);
  return (xff.length ? xff[xff.length - 1] : "desconeguda").slice(0, 64);
}

let supabase = null;
function client() {
  if (!supabase) {
    supabase = createClient(
      Deno.env.get("SUPABASE_URL") ?? "",
      Deno.env.get("CLAU_SECRETA") ?? Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "",
      { auth: { persistSession: false, autoRefreshToken: false } },
    );
  }
  return supabase;
}

Deno.serve(async (req: Request) => {
  const origin = req.headers.get("origin");
  const j = (body: unknown, status = 200) => json(body, status, origin);
  if (!ANY && origin && !ORIGINS.includes(origin)) return j({ valid: false }, 403);
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors(origin) });
  if (req.method !== "POST") return j({ valid: false }, 405);

  let token = "";
  try {
    const raw = await req.text();
    if (raw.length > MAX_BODY) return j({ valid: false }, 413);
    token = JSON.parse(raw).token;
  } catch {
    return j({ valid: false }, 400);
  }

  // Els tokens són 64 caràcters hexadecimals. Qualsevol altra cosa es descarta sense tocar la base de dades.
  if (typeof token !== "string" || !/^[0-9a-f]{64}$/.test(token)) return j({ valid: false });

  const db = client();
  const { data, error } = await db.rpc("verificar_token", { p_token: token, p_ip: clientIp(req) });
  if (error || !data) {
    console.error("verificar_token ha fallat:", error ? error.message : "sense dades");   // mai es registra el token
    return j({ valid: false, error: true }, 500);
  }
  if (!data.valid) return j({ valid: false, limited: data.limited ?? false }, data.limited ? 429 : 200);

  // Enllaç temporal (60 s) a la foto privada
  let foto_url = null;
  if (data.foto_path) {
    const { data: signed } = await db.storage.from("fotos").createSignedUrl(data.foto_path, 60);
    foto_url = signed?.signedUrl ?? null;
  }

  return j({
    valid: true,
    numero_socio: data.numero_socio,
    nombre: data.nombre,
    apellidos: data.apellidos,
    foto_url,
  });
});
