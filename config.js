// Configuració pública de la web (aquí NO va cap clau secreta).
window.CONFIG = {
  SUPABASE_URL: "https://kxgrojwxjefzpmrbwzdz.supabase.co",
  // Clau PÚBLICA (Supabase > Project Settings > API Keys > Publishable key). Pot anar a GitHub.
  PUBLISHABLE_KEY: "sb_publishable_GArRJwb-9lOEFXStFMBClA_9U1Vhx6a",
  // Adreça de la web (sense barra final). És la que porta el QR.
  WEB_URL: "https://provesbasquetalella.github.io/carnet-socis-alella",
  // Nom (slug) de la funció de verificació a Supabase: és el final de la seva URL /functions/v1/<nom>
  FUNCIO: "super-worker",
  TEMPORADA: "2026/27",
  DOMINI: "socios.invalid"
};
