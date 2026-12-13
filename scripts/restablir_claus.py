#!/usr/bin/env python3
"""
Restableix la clau d'un o més socis i desa les noves claus provisionals en un fitxer.
Serveix per: claus oblidades, o recuperar l'accés quan s'ha perdut el fitxer claus_inicials_*.csv.
Cada soci rebrà una clau NOVA i ÚNICA, i la web li demanarà que en triï una de pròpia en entrar.

Ús (només a l'ordinador de l'administrador; necessita .env amb SUPABASE_URL i SUPABASE_SECRET_KEY):
  python scripts/restablir_claus.py 0011                # un soci
  python scripts/restablir_claus.py 0011 0012 0013      # diversos
  python scripts/restablir_claus.py --tots              # tots els socis (demana confirmació)
  python scripts/restablir_claus.py --tots --dry-run    # només mostra a qui afectaria
Genera claus_inicials_AAAAMMDD-HHMM.csv (mateix format que l'alta). No el pugis mai a GitHub.
"""
import argparse, csv, os, re, secrets, sys
from datetime import datetime
from pathlib import Path
import requests
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
ALFABET = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"


def genera_clau(n=12):
    while True:
        c = "".join(secrets.choice(ALFABET) for _ in range(n))
        if any(x.islower() for x in c) and any(x.isupper() for x in c) and any(x.isdigit() for x in c):
            return c


def main():
    ap = argparse.ArgumentParser(description="Restableix claus de socis")
    ap.add_argument("numeros", nargs="*", help="números de soci (4 dígits)")
    ap.add_argument("--tots", action="store_true", help="tots els socis")
    ap.add_argument("--dry-run", action="store_true", help="no canvia res")
    args = ap.parse_args()
    if bool(args.numeros) == args.tots:
        sys.exit("Indica números de soci (p. ex. 0011 0012) o bé --tots.")
    for n in args.numeros:
        if not re.fullmatch(r"[0-9]{4}", n):
            sys.exit(f"Número de soci no vàlid: {n}")

    load_dotenv(RAIZ / ".env")
    url = (os.getenv("SUPABASE_URL") or "").rstrip("/")
    clau = os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY") or ""
    if not url or not clau:
        sys.exit("Falta SUPABASE_URL o SUPABASE_SECRET_KEY al fitxer .env")
    H = {"apikey": clau}
    if not clau.startswith("sb_"):
        H["Authorization"] = f"Bearer {clau}"

    params = {"select": "id,numero_socio,nombre,apellidos", "order": "numero_socio"}
    if args.numeros:
        params["numero_socio"] = "in.(" + ",".join(args.numeros) + ")"
    r = requests.get(f"{url}/rest/v1/socios", headers=H, params=params, timeout=30)
    if r.status_code != 200:
        sys.exit(f"No s'ha pogut llegir la llista de socis: {r.status_code} {r.text[:150]}")
    socis = r.json()
    trobats = {s["numero_socio"] for s in socis}
    for n in args.numeros:
        if n not in trobats:
            print(f"  avís: el soci {n} no existeix")
    if not socis:
        sys.exit("Cap soci per restablir.")
    print(f"Es restabliran les claus de {len(socis)} soci(s): " + ", ".join(s["numero_socio"] for s in socis))
    if args.dry_run:
        return print("Dry-run: no s'ha canviat res.")
    if args.tots and input("Escriu SI per continuar: ").strip() != "SI":
        sys.exit("Cancel·lat.")

    files, errors = [], 0
    for s in socis:
        nova = genera_clau()
        r = requests.put(f"{url}/auth/v1/admin/users/{s['id']}", headers={**H, "Content-Type": "application/json"}, timeout=30,
                         json={"password": nova, "user_metadata": {"numero_socio": s["numero_socio"], "must_change_password": True}})
        if r.status_code != 200:
            print(f"  ERROR {s['numero_socio']}: {r.status_code} {r.text[:120]}"); errors += 1; continue
        print(f"  restablerta  {s['numero_socio']} · {s['nombre']} {s['apellidos']}")
        files.append({"numero": s["numero_socio"], "nom": s["nombre"], "cognoms": s["apellidos"], "clau_inicial": nova})
    if files:
        sortida = RAIZ / f"claus_inicials_{datetime.now():%Y%m%d-%H%M}.csv"
        with open(sortida, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=["numero", "nom", "cognoms", "clau_inicial"]); w.writeheader(); w.writerows(files)
        try: os.chmod(sortida, 0o600)
        except OSError: pass
        print(f"\nClaus noves desades a: {sortida}\nReparteix cada clau per separat i NO pugis el fitxer a GitHub.")
    print(f"Fet: {len(files)} restablertes, {errors} errors.")


if __name__ == "__main__":
    main()
