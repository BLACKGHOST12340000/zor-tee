# -*- coding: utf-8 -*-
"""Scelle (signe) l'overlay de whitelist m10.

Deux modes :
- distribution (défaut) : signe le fichier livré src/zor_tee/m10_whitelist_overlay.json
  avec la clé de distribution embarquée (intégrité de distribution — plus
  d'avertissement « overlay NON signé » sur un clone propre) ;
- usager : ZOR_HMAC_SECRET=... python scripts/sceller_overlay_m10.py --usager
  signe l'overlay du data dir avec le secret d'exploitation (scellement fort).

Usage :
    python scripts/sceller_overlay_m10.py            # mode distribution
    ZOR_HMAC_SECRET=... python scripts/sceller_overlay_m10.py --usager
"""
import argparse
import hashlib
import hmac
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from zor_tee import m10  # noqa: E402  (charge _M10_GRADES_DOMAIN, _OVERLAY_DIST_KEY)


def sceller(chemin: str, cle: bytes) -> dict:
    with open(chemin, "r", encoding="utf-8") as f:
        payload = json.load(f)
    if not (isinstance(payload, dict) and payload.get("overlay") == "whitelist"
            and isinstance(payload.get("textids"), list)):
        raise SystemExit(f"overlay invalide : {chemin}")
    payload.pop("sha256", None)
    canon = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    payload["sha256"] = hmac.new(cle, m10._M10_GRADES_DOMAIN + canon.encode("utf-8"),
                                 hashlib.sha256).hexdigest()
    tmp = chemin + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, sort_keys=True, ensure_ascii=False, indent=1)
    os.replace(tmp, chemin)
    return {"chemin": chemin, "textids": len(payload["textids"]), "signe": True}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--usager", action="store_true",
                    help="signe avec ZOR_HMAC_SECRET (scellement d'exploitation fort)")
    args = ap.parse_args()
    if args.usager:
        secret = os.environ.get("ZOR_HMAC_SECRET")
        if not secret:
            raise SystemExit("ZOR_HMAC_SECRET requis pour --usager")
        cible = os.path.join(m10._grades_data_dir(), "m10_whitelist_overlay.json")
        if not os.path.exists(cible):
            raise SystemExit(f"aucun overlay usager à {cible} (persistez d'abord)")
        print(sceller(cible, secret.encode("utf-8")))
    else:
        cible = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                             "src", "zor_tee", "m10_whitelist_overlay.json")
        if not os.path.exists(cible):
            raise SystemExit(f"aucun overlay livré à {cible}")
        print(sceller(cible, m10._OVERLAY_DIST_KEY))
