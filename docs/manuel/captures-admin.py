#!/usr/bin/env python3
"""Refait les captures de la page d'administration en densité 4, sans serveur : la vraie page (amorces/admin), la vraie charte,
des données d'exemple, en Brume comme le manuel. À relancer quand la page change ou à chaque version, avant construire-pdf.py.

Même environnement que construire-pdf.py, plus Pillow :
    /tmp/manuel/bin/pip install pillow && /tmp/manuel/bin/python docs/manuel/captures-admin.py
"""
import base64, datetime, io, json, pathlib, sys

from PIL import Image
from playwright.sync_api import sync_playwright

RACINE = pathlib.Path(__file__).resolve().parent.parent.parent
SORTIE = RACINE / "docs" / "captures" / "administration"
CHARTE = RACINE / "charte"
sys.path.insert(0, str(RACINE / "amorces" / "admin"))
import page as admin  # noqa: E402

admin.BUNDLE_FORGE = str(RACINE)   # version et composants lus dans le script hibou du dépôt
MATIN = datetime.datetime(2026, 12, 25, 7, 45, tzinfo=datetime.timezone.utc)
T, H = int(MATIN.timestamp()), 3600


def demande(action, params, age):
    return {"id": action, "action": action, "params": params, "qui": "hibou-admin", "t": T - age, "statut": "réussi", "compte_rendu": ""}


COMPOSANTS = admin.composants_connus()
def personne(nom, equipes, role, fin, age, outil):
    vu = datetime.datetime.fromtimestamp(T - age, datetime.timezone.utc).isoformat()
    return {"nom": nom, "equipes": equipes, "role": role, "fin": fin, "activite": [vu, outil]}


def regle(action, libelle, risque, mode):
    return {"action": action, "libelle": libelle, "risque": risque, "mode": mode, "seul_interdit": risque == "élevé"}


PROPOSITION = {
    "id": "20261225-1", "ticket": 12, "libelle": "Mettre un port en accès sur un VLAN", "equipement": "sw1", "risque": "moyen",
    "sources": [{"page": "Règles des ports téléphone", "relu": True}],
    "difference": " interface GigabitEthernet1/0/5\n-  switchport access vlan 10\n+  switchport access vlan 30",
    "retour": ["interface GigabitEthernet1/0/5", " switchport access vlan 10"],
}
DONNEES = {   # même forme que donnees() dans amorces/admin/page.py
    "moi": "principal", "maintenant": T, "version": admin.version_bundle(), "hote_vu": T,
    "serveurs": [{"role": r, "en_marche": True, "version": admin.version_bundle()} for r in ("forge", "doc", "dev")],
    "cartes": [{"role": "doc", "pourcent": 62, "charge": True}, {"role": "dev", "pourcent": 71, "charge": True}],
    "llm_en_cours": 1, "llm_en_attente": 0,
    "sauvegardes": {"forge": T - 4 * H, "hors_cluster": T - 3 * H, "restauration": T - 17 * 24 * H, "restauration_echec": False, "hors_cluster_echec": False},
    "disques": [{"role": "forge", "pourcent": 58}, {"role": "doc", "pourcent": 25}, {"role": "dev", "pourcent": 29}],
    "liste_sauvegardes": [{"vol": f"s:{n}", "t": T - 4 * H - n * 24 * H, "taille": 22_400_000_000 - n * 90_000_000, "note": ""} for n in range(3)],
    "secrets": {"jours": 90, "t": T - 33 * 24 * H},
    "a_activer": [], "pistes": [],
    "avis": {"tickets": [], "chat": None, "forge": ""},
    "usage": {"Chat": 412, "Hibou · Code": 761, "Complétion dans l’éditeur": 254},
    "controles": {"ok": 38, "attention": 0, "echec": 0}, "completion": None,
    "personnes": [personne("hibou-admin", "doc,dev", "principal", "7c1e", H, "Administration"), personne("alice", "doc,dev", None, "9f2a", 2 * H, "Chat"),
                  personne("bruno", "dev", "administrateur", "41bd", 15 * H, "Hibou · Code"), personne("carole", "doc", None, "e07d", 16 * H, "Chat"),
                  personne("driss", "doc", None, "5a38", 40 * H, "Chat")],
    "regles": [regle("port-description", "Changer la description d’un port", "faible", "seul"), regle("vlan-ajouter", "Ajouter un VLAN", "faible", "attendre"),
               regle("port-acces-vlan", "Mettre un port en accès sur un VLAN", "moyen", "attendre"), regle("port-desactiver", "Désactiver un port", "élevé", "attendre")],
    "erreur_regles": "", "appliques": [], "arret": False, "acces": [], "propositions": [PROPOSITION],
    "composants": COMPOSANTS, "composants_actifs": [c["id"] for c in COMPOSANTS if c["id"] != "partage"],
    "demandes": [demande("diagnostic", {}, 2 * H), demande("comptes-ajouter", {"id": "alice"}, 15 * H), demande("mettre-a-jour", {"role": "forge"}, 34 * H)],
}


def charte_css():
    """/charte.css comme page_erreur() le compose sur forge : polices intégrées, jetons, composants."""
    polices = "".join(
        f'@font-face {{ font-family: "{nom}"; src: url(data:font/woff2;base64,{base64.b64encode((CHARTE / "commun/fonts" / f"{fic}.woff2").read_bytes()).decode()}) format("woff2"); font-weight: {poids}; }}\n'
        for nom, fic, poids in (("Fraunces", "Fraunces-variable", "500 600"), ("Inter", "Inter-variable", "100 900"), ("JetBrains Mono", "JetBrainsMono-500", "500")))
    jetons = "\n".join(l for l in (CHARTE / "commun/hibou-jetons.css").read_text(encoding="utf-8").splitlines() if not l.startswith("@font-face"))
    return polices + jetons + "\n" + (CHARTE / "components/bundle.css").read_text(encoding="utf-8")


def servir(route):
    chemin = route.request.url.split("/", 3)[3].split("?")[0]
    if chemin == "":
        route.fulfill(body=admin.page("hibou-admin"), content_type="text/html; charset=utf-8")
    elif chemin == "charte.css":
        route.fulfill(body=charte_css(), content_type="text/css; charset=utf-8")
    elif chemin == "donnees":
        route.fulfill(body=json.dumps(DONNEES), content_type="application/json")
    else:
        route.abort()


def prendre(nav, nom, onglet, titre, largeur=1400, hauteur=900, entiere=True, clic=None):
    ctx = nav.new_context(viewport={"width": largeur, "height": hauteur}, device_scale_factor=4, color_scheme="light",
                          reduced_motion="reduce", locale="fr-FR", timezone_id="Europe/Paris")
    p = ctx.new_page()
    p.clock.set_fixed_time(MATIN)
    p.route("**/*", servir)
    p.goto(f"http://hibou.lan/#{onglet}")
    p.get_by_role("heading", name=titre, exact=True).wait_for()
    if clic:
        p.get_by_role("button", name=clic, exact=True).click()
        p.locator("dialog[open]").wait_for()
    p.evaluate("document.fonts.ready")
    p.wait_for_timeout(300)
    image = Image.open(io.BytesIO(p.screenshot(full_page=entiere))).convert("RGB")
    # 256 couleurs suffisent à ces écrans en aplats : trois fois plus léger, sans différence visible.
    image.quantize(256, dither=Image.Dither.NONE).save(SORTIE / f"{nom}.png", optimize=True)
    print(f"{nom}.png : {image.width} x {image.height}, {(SORTIE / f'{nom}.png').stat().st_size // 1024} Ko")
    ctx.close()


SORTIE.mkdir(parents=True, exist_ok=True)
with sync_playwright() as pw:
    nav = pw.chromium.launch()
    prendre(nav, "accueil", "accueil", "Bonjour")
    prendre(nav, "serveurs", "serveurs", "Serveurs")
    prendre(nav, "personnes", "personnes", "Personnes", hauteur=960, entiere=False, clic="alice")
    prendre(nav, "infra", "nuit", "Hibou · Infra", largeur=1200)
    nav.close()
