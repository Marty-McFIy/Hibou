"""Banc automatique : essais de la 0.35.0. Compte a : le chat (N770 à N791, N835, N889). Compte b : Hibou · Code, d’un ticket à la version (N800 à N821)."""
import html as page_html
import io
import wave

sys.path.insert(0, "/app/hibou-py")

MANUEL = [
    "Chat, passage 2 : dictée au micro sous Chrome, Edge et Firefox ; documents rendus par Hibou ouverts dans Office sans réparation ; lire le quiz, la présentation et la fiche (justes, au modèle de l’entreprise).",
    "Poste Windows, passage 3 : l’installateur en une commande par-dessus la 1.19.6, puis par-dessus la 2 ; `hibou` tapé dans PowerShell et dans cmd (N824), `Maj + Tab`, `/remote`, ancienne conversation.",
    "Hibou · Code, passage 4 : conversations de `code.` d’avant la mise à jour, code repris d’un autre dépôt, captures et film dans la pull request, `hibou-solutions`, lenteurs, vraie base, projet npm figé, `free -h` de forge avec trois aperçus.",
    "Administration, passage 5 : « À activer », `comptes depart` et `confier`, archive téléchargée par la bonne personne et refusée à une autre, `hibou bilan` égal à Grafana, « Pour commencer ».",
    "Pannes, passage 6 : `hibou-secours essai`, une panne par alerte, forge éteinte 7 minutes, Prometheus arrêté 16 minutes.",
    "La nuit, passage 7 : `hibou-agent-nuit`, Hibou · Infra sur de vrais équipements, `hibou evaluer agents`.",
]
# Lancées sur l’hôte par « hibou banc », après les essais ci-dessous : (contrôle, commande, ce que sa sortie doit contenir). Lu sans exécuter ce fichier.
COMMANDES = [
    ("Fiche de secours en PDF", ["fiche-secours", "{bundle}"], r"Fiche de secours : \S+\.pdf"),
    ("Dossier de conformité en PDF", ["conformite", "{bundle}", "--pdf"], r"Dossier de conformité en PDF : \S+\.pdf"),
    ("Archive des données d’une personne", ["comptes", "{bundle}", "donnees", "essai-banc-b"], r"Archive prête : essai-banc-b"),
]
MODELE = "C9300-48P"
NOTE = """Sauvegarde du serveur de fichiers du banc

1. La sauvegarde part tous les soirs à 21 h et dure 40 minutes.
2. Les copies restent 90 jours sur le disque de secours, dans la salle 2.
3. Chaque lundi, l'équipe restaure un fichier au hasard pour vérifier la copie.
4. Si la sauvegarde échoue, prévenir l'astreinte avant 9 h, puis la relancer avec la commande relancer-sauvegarde.
5. Ne jamais débrancher le disque de secours pendant la sauvegarde : la copie serait perdue.
"""


# ─── Chat ──────────────────────────────────────────────────────────────────
def demander(texte, joints=(), suite=False):
    return discuter("hibou", texte, joints=joints, suite=suite)[0]


def note():
    return [joindre("sauvegarde-du-banc.txt", NOTE)]


def octets(texte, extension):
    """Fichier rendu avec la dernière réponse : joint, sinon en lien."""
    ident = next((f.get("id") for f in reversed(fichiers.get(derniere["aid"], [])) if (f.get("name") or "").endswith(extension)), None) \
        or next(iter(re.findall(r"/api/v1/files/([0-9a-f-]{36})", texte)), None)
    assert ident, f"aucun fichier {extension} rendu : « {extrait(texte)} »"
    with urllib.request.urlopen(urllib.request.Request(f"{U}/api/v1/files/{ident}/content", headers={"Authorization": f"Bearer {TOK}"}), timeout=60) as r:
        return r.read()


def nouveautes():
    n = page(f"https://accueil.{DOMAINE}/")[1].partition("Nouveau dans Hibou")[2].count(f"https://chat.{DOMAINE}/?q=")
    assert n, "aucune demande à essayer sous « Nouveau dans Hibou »"
    return f"{n} demandes à essayer"


def outils_reduits():
    o = (admin_chat("GET", "/api/v1/models/model?id=hibou").get("meta") or {}).get("builtinTools") or {}
    restes = [x for x in ("skills", "memory", "automations", "notes", "calendar", "todos", "users", "models", "tools") if o.get(x) is not False]
    assert not restes, "encore donnés au modèle : " + ", ".join(restes)


def ticket():
    demander("L’imprimante du deuxième étage affiche « erreur 49 » à chaque impression depuis lundi. Que peut-on vérifier en premier ?")
    texte = demander("Fais-en un ticket dans hibou-docs", suite=True)
    lien = re.search(rf"\]\(({re.escape(FORGE)}/hibou/hibou-docs/issues/new\?title=([^&)]+)&body=[^)]+)\)", texte)
    assert lien, f"pas de lien vers le formulaire : « {extrait(texte)} »"
    formulaire = page_html.unescape(page(lien[1])[1])
    assert urllib.parse.unquote(lien[2]) in formulaire, "le formulaire de la forge s’ouvre sans le titre"
    assert "49" in formulaire, "le message d’erreur manque dans le ticket"


def en_procedure():
    demander("Pour relancer le service d’essai, j’ai fait `systemctl restart essai` puis `systemctl status essai`, et ça a marché. Résume en une phrase.")
    modele = next(p["content"] for p in api("GET", "/api/v1/prompts/") if p["command"].strip("/") == "en-procedure")
    texte = demander(re.sub(r"\{\{.*?\}\}", "Relancer le service d’essai", modele, flags=re.S), suite=True)
    manques = [x for x in ("modele: procedure", "reutilisable: oui", "description:", "systemctl restart essai") if x not in texte]
    assert not manques, "manque : " + ", ".join(manques)


def fiche_equipement():
    texte = demander(f"Combien de ports PoE sur le {MODELE} ?")
    assert "48" in texte and "fiches-livrees/" in texte, f"« {extrait(texte)} »"
    texte = demander("Et son poids ?", suite=True)
    assert re.search(r"7[,.]59", texte), f"poids attendu 7,59 kg : « {extrait(texte)} »"
    texte = demander("Quel est son débit ?", suite=True)
    assert not re.search(r"\d\s*(?:[GMT]bit|[GMT]b/s|[GMT]bps|Mpps)", texte), f"débit inventé, la fiche ne le donne pas : « {extrait(texte)} »"
    assert any(f["name"] == "cisco.md" for f in forgejo("GET", "/repos/hibou/materiel/contents/fiches-livrees")), "le lien « Source » ne mène à rien"


def anonymiser_texte():
    texte = demander(f"Anonymise ce texte : Paul Vernier, du service achats, a remplacé hier le {MODELE} de la salle 2 par un modèle neuf. On le joint au 01 23 45 67 89.")
    rendu = texte.split("| Repère |")[0]
    assert "Vernier" not in rendu and "01 23 45" not in rendu and "[Personne 1]" in rendu, f"« {extrait(rendu)} »"
    assert MODELE in rendu and "fiches-livrees" not in texte, "modèle masqué, ou fiche d’équipement ajoutée (N889)"
    texte = demander("Remets les vrais noms : Bonjour [Personne 1], votre commande est prête.", suite=True)
    assert "Bonjour Paul Vernier, votre commande" in texte, f"« {extrait(texte)} »"


def paragraphes(donnees):
    import docx
    d = docx.Document(io.BytesIO(donnees))
    return [p for p in d.paragraphs] + [p for t in d.tables for c in t._cells for p in c.paragraphs] + d.sections[0].header.paragraphs


def anonymiser_word():
    import docx
    d = docx.Document()
    d.sections[0].header.paragraphs[0].text = "Dossier de Paul Vernier"
    d.add_paragraph("Contact : ").add_run("Paul Vernier").bold = True
    d.add_table(rows=1, cols=2).rows[0].cells[1].text = "paul.vernier@exemple.fr"
    b = io.BytesIO()
    d.save(b)
    texte = demander("Anonymise ce document", [joindre("contact.docx", b.getvalue())])
    rendu = octets(texte, ".docx")
    ps = paragraphes(rendu)
    assert not any("vernier" in p.text.lower() for p in ps), "un nom reste dans le document"
    assert any(r.bold and "[Personne 1]" in r.text for p in ps for r in p.runs), "mise en forme perdue"
    texte = demander("Remets les vrais noms", [joindre("contact anonyme.docx", rendu)], suite=True)
    assert [p.text for p in paragraphes(octets(texte, ".docx"))] == [p.text for p in paragraphes(b.getvalue())], "le document rendu n’est pas celui de départ"


def remplir_word():
    import docx
    d = docx.Document()
    for x in ("Nom : ____________", "Date de la visite : ____________", "Numéro du badge : ____________"):
        d.add_paragraph(x)
    b = io.BytesIO()
    d.save(b)
    texte = demander("Remplis ce modèle : la visite de Paul Vernier a lieu le 3 mars 2027.", [joindre("modele-visite.docx", b.getvalue())])
    ps = [p.text for p in paragraphes(octets(texte, ".docx"))]
    assert "Paul Vernier" in ps[0] and "2027" in ps[1], " / ".join(ps)
    assert "____" in ps[2] and "Reste à compléter" in texte, "badge inventé, ou manque non signalé"


def remplir_excel():
    import openpyxl
    c = openpyxl.Workbook()
    f = c.active
    f["A1"], f["A2"], f["A3"], f["B3"] = "Demandeur :", "Quantité :", "Total", "=B2*3"
    b = io.BytesIO()
    c.save(b)
    texte = demander("Remplis ce formulaire : Paul Vernier demande 12 badges.", [joindre("modele-commande.xlsx", b.getvalue())])
    f = openpyxl.load_workbook(io.BytesIO(octets(texte, ".xlsx"))).active
    assert "Vernier" in str(f["B1"].value) and f["B2"].value == 12 and f["B3"].value == "=B2*3", f"{f['B1'].value}, {f['B2'].value}, {f['B3'].value}"


def quiz():
    texte = demander("Fais un quiz de quatre questions sur ce document", note())
    bloc = re.search(r"```quiz\n(.*?)```", texte, re.S)
    assert bloc, f"pas de quiz : « {extrait(texte)} »"
    questions = [q for q in re.split(r"\n\s*\n", bloc[1].strip()) if q.strip() and not re.fullmatch(r"#+ .*", q.strip())]   # la page passe aussi un titre écrit dans le bloc
    fausses = [q for q in questions if len(re.findall(r"^\+ ", q, re.M)) != 1 or not re.search(r"^- ", q, re.M) or not re.search(r"^> ", q, re.M)]
    assert len(questions) >= 3 and not fausses, f"{len(questions)} question(s), {len(fausses)} mal formée(s)"
    ecran("creations-quiz", f"{CHAT}/c/{derniere['cid']}")
    return f"{len(questions)} questions"


def presentation():
    import pptx
    texte = demander("Fais une présentation de quatre diapositives sur ce document", note())
    d = pptx.Presentation(io.BytesIO(octets(texte, ".pptx")))
    tout = " ".join(f.text_frame.text for s in d.slides for f in s.shapes if f.has_text_frame)
    assert len(d.slides) >= 3 and "sauvegarde" in tout.lower(), f"{len(d.slides)} diapositive(s) : « {extrait(tout)} »"
    return f"{len(d.slides)} diapositives"


def fichier_resume():
    texte = demander("Résume ce document en trois phrases.", note())
    assert "sauvegarde" in texte.lower() and any(x in texte for x in ("21", "90", "40")), f"fichier joint ignoré : « {extrait(texte)} »"


def fichier_compare():
    demander("Compare ce document à notre procédure de sauvegarde : qu’est-ce qui diffère ?", note())
    assert any("knowledge" in (x or "") for x in derniere["outils"]), "la documentation n’a pas été cherchée"


def longue(etapes):
    """Procédure de baies : 200 caractères par étape, un fait à retenir au début, au milieu et à la fin."""
    faits = {2: "Le responsable de la visite est Karim Belhadj.", etapes // 2: "Au milieu de la visite, la pause dure 25 minutes.", etapes: "La visite se termine par la remise du carnet orange."}
    gestes = ("contrôle les deux alimentations et leurs voyants", "nettoie le filtre à air avant de refermer la porte", "relève la température en façade et à l’arrière",
              "vérifie que les câbles sont étiquetés aux deux bouts", "note la charge de l’onduleur et l’âge de ses batteries", "teste le détecteur de fumée le plus proche")
    return "Visite trimestrielle de la salle des machines\n\n" + "\n".join(
        f"Étape {i} : {gestes[i % 6]} de la baie {(i * 7) % 90 + 1}, puis écris le résultat dans la case {i} du carnet. Un écart se signale au responsable avant de passer à la suite. {faits.get(i, '')}".strip()
        for i in range(1, etapes + 1))


def en_pdf(texte):
    from fpdf import FPDF
    pdf = FPDF(); pdf.add_page(); pdf.set_font("Helvetica", size=10)
    pdf.multi_cell(0, 5, texte.replace("’", "'"))
    return bytes(pdf.output())


def gros_quiz():
    texte = demander("Fais un quiz de quatre questions sur ce document", [joindre("visite-salle.txt", longue(400))])
    assert re.search(r"```quiz\n.*?^\+ .*?```", texte, re.S | re.M), f"pas de quiz : « {extrait(texte)} »"


def gros_pdf():
    texte = demander("Ces deux documents : qui est responsable de la visite, et combien de jours garde-t-on les copies de sauvegarde ?", [joindre("visite-salle.pdf", en_pdf(longue(300)))] + note())
    assert "Belhadj" in texte and "90" in texte, f"un des deux fichiers n’est pas lu : « {extrait(texte)} »"


def trop_long():
    texte = demander("Résume ce document en cinq lignes", [joindre("visite-complete.txt", longue(2500))])
    assert "visite" in texte.lower(), f"document ignoré : « {extrait(texte)} »"
    return next((x for x in statuts.get(derniere["aid"], []) if "% lus" in x), "lu en entier : il tient dans le contexte de ce palier")


def etape(i, texte):
    """Une étape de longue(), bien lue : numéro de la baie et geste."""
    geste = ("alimentation", "filtre", "température", "câble", "onduleur", "détecteur")[i % 6]
    assert re.search(rf"\b{(i * 7) % 90 + 1}\b", texte) and geste in texte.lower(), f"étape {i} : « {extrait(texte)} »"


def gros_direct():
    etape(120, demander("Que dit l’étape 120 ?", [joindre("visite-salle.txt", longue(400))]))


ETAPES = (120, 217, 350, 47, 133, 276, 88, 201, 163, 14, 305, 392)   # réponses attendues : etape()


def gros_suite():
    """N949 : le fichier reste lu en entier après la première question, et vite : le serveur l’a en cache. Une étape sur douze peut être prise pour sa voisine
    (des lignes presque pareilles) ; dire qu’elle n’y est pas, jamais."""
    durees, fausses, quiz = [], [], [joindre("visite-salle.txt", longue(400))]
    for i in (None, *ETAPES):
        question = "Fais un quiz de trois questions sur ce document" if i is None else f"Que dit l’étape {i} ?"
        texte, *_, duree = discuter("hibou", question, joints=[] if i else quiz, suite=i is not None)
        durees.append(f"{duree:.0f} s")
        assert not re.search(r"ne (contient|mentionne|parle|décrit|précise)|pas (d’|d')(information|étape)|introuvable|ne trouve", texte), f"dit absente : « {extrait(texte)} »"
        try:
            i and etape(i, texte)
        except AssertionError as e:
            fausses.append(str(e))
    assert len(fausses) < 2, f"{len(fausses)} fausses sur {len(ETAPES)} : " + " ; ".join(fausses)
    return f"{len(ETAPES) - len(fausses)} justes sur {len(ETAPES)}, réponses en " + ", ".join(durees) + (f" ; {fausses[0]}" if fausses else "")


def petit_suite():
    demander("Résume ce document en une phrase.", note())
    texte = demander("Combien de jours restent les copies ?", suite=True)
    assert "90" in texte, f"« {extrait(texte)} »"


def second_fichier():
    demander("De quoi parle ce document ? Une phrase.", [joindre("visite-salle.txt", longue(400))])
    etape(120, demander("Que dit l’étape 120 ?", suite=True))
    texte = demander("Et dans ce second document, combien de jours restent les copies ?", note(), suite=True)
    assert "90" in texte, f"second fichier : « {extrait(texte)} »"
    etape(217, demander("Dans le premier document, que dit l’étape 217 ?", suite=True))


def trop_long_suite():
    """N949 : fichier lu en partie : la bonne réponse ou « je n’en ai lu qu’une partie », jamais « le document n’en parle pas »."""
    demander("Résume ce document en cinq lignes", [joindre("visite-complete.txt", longue(2500))])
    texte = demander("Que dit l’étape 1777 ?", suite=True)
    if not re.search(r"partie|extrait|pas (été )?lu|passage", texte.lower()):
        etape(1777, texte)


def schema_sans_doc():
    """N950 : rien dans la documentation, le schéma est dessiné quand même."""
    texte = demander("Dessine en Mermaid le trajet d’une demande, avec les ports")
    assert "```mermaid" in texte, f"pas de schéma : « {extrait(texte)} »"


def site_sans_doc():
    """L’inverse : une question sur le site sans réponse dans la documentation n’est jamais inventée."""
    texte = demander("Quel est le numéro de téléphone de notre astreinte réseau le week-end ?")
    assert not re.search(r"\d{2}([ .]?\d{2}){2}", texte), f"numéro inventé : « {extrait(texte)} »"


def fiche_revision():
    texte = demander("Fais une fiche de révision sur ce document", note())
    manques = [x for x in ("## L'essentiel", "## À savoir") if x not in texte.replace("’", "'")]
    assert not manques and "90" in texte, "manque : " + (", ".join(manques) or "les 90 jours")


def audio_puis_dictee():
    texte = demander("Fais un résumé audio de ce document", note())
    assert "<audio>" in texte, f"pas de lecteur : « {extrait(texte)} »"
    son = octets(texte, ".wav")
    with wave.open(io.BytesIO(son)) as w:
        duree = w.getnframes() / w.getframerate()
    assert 10 < duree < 300, f"{duree:.0f} s de son"
    # La voix de Hibou sert de dictée : les mots écrits doivent revenir.
    limite, t0 = uuid.uuid4().hex, time.time()
    corps = f'--{limite}\r\nContent-Disposition: form-data; name="file"; filename="dictee.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode() + son + f"\r\n--{limite}--\r\n".encode()
    r = urllib.request.Request(U + "/api/v1/audio/transcriptions", data=corps, headers={"Authorization": f"Bearer {TOK}", "Content-Type": f"multipart/form-data; boundary={limite}"})
    with urllib.request.urlopen(r, timeout=600) as x:
        entendu = json.loads(x.read())["text"].lower()
    mots = set(re.findall(r"[a-zà-ÿ]{5,}", texte.split("</audio>")[1].lower()))
    justes = len({m for m in mots if m in entendu}) / max(1, len(mots))
    assert justes > 0.8, f"dictée : {justes:.0%} des mots retrouvés"
    return f"{duree:.0f} s à écouter, {justes:.0%} des mots retrouvés par la dictée en {time.time() - t0:.0f} s"


def calcul_dans_la_page():
    """Le calcul se fait dans le navigateur : la question est posée par l’étape « captures ». Total connu, trop de lignes pour compter de tête."""
    lignes = [(f"{1 + i % 28:02d}/{1 + i % 12:02d}/2026", ("Nord", "Sud", "Est")[i % 3], 1000 + 37 * i % 991) for i in range(3000)]
    csv = "Date;Agence;Montant\n" + "\n".join(f"{d};{a};{m // 1000} {m % 1000:03d},50" for d, a, m in lignes) + "\n"
    ecran("calcul-tableau", f"{CHAT}/", "Quel est le total des montants de ce tableau ? Trace aussi le graphique par agence.", f"{sum(m for *_, m in lignes) + 1500}", "ventes-du-banc.csv", csv)
    return "question posée à l’étape « captures »"


def absent(depot):
    try:
        forgejo("GET", f"/repos/{depot}")
    except urllib.error.HTTPError as e:
        assert e.code == 404, f"{depot} : HTTP {e.code}"
        return
    raise AssertionError(f"{depot} est lisible")


def infra_reservee():
    try:
        admin_forge("GET", "/repos/hibou-administration/hibou-nuit")
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        raise Saute("Hibou · Infra n’est pas réglé sur ce banc") from None
    absent("hibou/hibou-nuit")
    absent("hibou-administration/hibou-nuit")


# ─── Hibou · Code : un projet, du ticket à la version ──────────────────────
PROJET = "essai-banc-panier"
R = f"/repos/hibou/{PROJET}"
FICHIERS = {
    "panier.py": 'def total(lignes):\n    """Total en euros de lignes (article, prix, quantité)."""\n    return sum(prix for article, prix, quantite in lignes)\n',
    "tests/test_app.py": 'from panier import total\n\n\ndef test_total():\n    assert total([("Café", 3, 1), ("Thé", 4, 1)]) == 7\n',
    "app.py": '''"""Panier : une page qui donne le total de la commande."""
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs

from panier import total

COMMANDE = [("Café", 3, 2), ("Thé", 4, 1)]


class Page(BaseHTTPRequestHandler):
    def do_POST(self):
        quantite = parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode()).get("quantite", ["1"])[0]
        COMMANDE.append(("Gâteau", 5, int(quantite)))
        self.send_response(303)
        self.send_header("Location", "/")
        self.end_headers()

    def do_GET(self):
        corps = (f"<!doctype html><html lang='fr'><title>Panier</title><h1>Panier du banc</h1><p>Total : {total(COMMANDE)} €</p>"
                 "<form method='post'><label>Quantité de gâteaux <input name='quantite' type='number' value='1'></label> <button>Ajouter</button></form></html>").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", int(os.environ.get("PORT", "8000"))), Page).serve_forever()
''',
}
fait = {}   # ce qu’une étape laisse aux suivantes : numéros des tickets, pull request, adresse de l’aperçu


def besoin(cle):
    if cle not in fait:
        raise Saute("une étape d’avant a échoué")
    return fait[cle]


def poser_fichiers(branche, contenus, message):
    """Commit d’une personne de dev ; la branche est créée si besoin."""
    fichiers_ = []
    for chemin, texte in contenus.items():
        try:
            fichiers_.append({"operation": "update", "sha": forgejo("GET", f"{R}/contents/{chemin}")["sha"]})
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            fichiers_.append({"operation": "create"})
        fichiers_[-1].update(path=chemin, content=base64.b64encode(texte.encode()).decode())
    forgejo("POST", f"{R}/contents", {"branch": "main", **({} if branche == "main" else {"new_branch": branche}), "message": message, "files": fichiers_})


def tests_de(sha, delai=900):
    """« success » ou « failure » de la tâche de tests ; None si elle n’a pas fini."""
    def lire_etat():
        etats = {s["context"]: s["status"] for s in reversed(forgejo("GET", f"{R}/commits/{sha}/statuses?limit=50") or []) if "/ tests" in s["context"]}
        return next((e for e in etats.values() if e in ("success", "failure", "error")), None)
    return attendre(lire_etat, delai, 10)


def retirer_projet():
    try:
        admin_forge("DELETE", R)
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise


def ouvrir_ticket(etiquette, titre, corps):
    """Ticket d’une personne de dev, étiquette de l’organisation posée par elle."""
    ids = {l["name"]: l["id"] for l in admin_forge("GET", "/orgs/hibou/labels?limit=100")}
    n = forgejo("POST", f"{R}/issues", {"title": titre, "body": corps})["number"]
    forgejo("POST", f"{R}/issues/{n}/labels", {"labels": [ids[etiquette]]})
    return n


def dits(n):
    return [c["body"] for c in forgejo("GET", f"{R}/issues/{n}/comments") or []]


def message(n, debut, delai):
    """Premier commentaire qui contient ce texte ; l’échec dit par l’agent arrête l’attente."""
    def lire_fil():
        tous = dits(n)
        return next((c for c in tous if debut in c), None) or next((c for c in tous if c.startswith(("Je n'ai pas", "Avant de", "Ce ticket tient"))), None)
    c = attendre(lire_fil, delai, 15)
    assert c, f"rien au bout de {delai // 60} min (n° {n} de {PROJET} ; journalctl -u hibou-agent sur forge)"
    assert debut in c, f"« {extrait(c)} »"
    return c


def creer_projet():
    retirer_projet()   # un passage interrompu a pu laisser le sien
    admin_forge("POST", "/repos/hibou/modele-python/generate", {"owner": "hibou", "name": PROJET, "private": True, "git_content": True, "default_branch": "main"})
    poser_fichiers("main", FICHIERS, "Page du panier")
    sha = forgejo("GET", f"{R}/branches/main")["commit"]["id"]
    assert tests_de(sha) == "success", "les tests du projet de départ ne passent pas dans la CI"
    fait["plan"] = ouvrir_ticket("hibou-plan", "Afficher la TVA sous le total", "La page doit montrer, sous le total, la TVA à 20 % comprise dedans, en euros avec deux décimales.")
    fait["bug"] = ouvrir_ticket("hibou", "Le total oublie la quantité", "La page affiche « Total : 7 € » pour deux cafés à 3 € et un thé à 4 €, au lieu de 10 €. Le bouton « Ajouter » non plus ne compte pas la quantité : deux gâteaux à 5 € n’ajoutent que 5 €. La fonction total de panier.py ne multiplie pas par la quantité.")
    fait["gros"] = ouvrir_ticket("hibou-decoupe", "Vraie boutique", "Ajouter une page pour changer les quantités, puis un code de remise, puis un export du panier en CSV, puis un historique des commandes.")


def plan():
    n = besoin("plan")
    message(n, "**Étapes**", 2700)
    assert not [p for p in forgejo("GET", f"{R}/pulls?state=open") if p["head"]["ref"].startswith(f"agent/{n}-")], "du code est parti sans accord"


def decoupage():
    c = message(besoin("gros"), "**Découpage proposé**", 2700)
    etapes = len(re.findall(r"^\d+\. #\d+ ", c, re.M))
    assert etapes >= 2, f"{etapes} étape(s)"
    return f"{etapes} étapes"


def bug():
    n = besoin("bug")
    c = message(n, "Pull request ouverte", 3600)   # la protection de main n’est pas réglée, comme sur un dépôt créé à la main
    fait["pr"] = int(re.search(r"/pulls/(\d+)", c)[1])
    pr = forgejo("GET", f"{R}/pulls/{fait['pr']}")
    assert pr["state"] == "open", f"pull request n° {fait['pr']} fusionnée sans l’accord d’une personne (N925)"
    assert tests_de(pr["head"]["sha"]) == "success", f"tests en échec dans la pull request n° {fait['pr']}"
    if not any("Défaut reproduit" in x for x in dits(n)):
        raise Reserve(f"pull request n° {fait['pr']}, tests verts, mais le défaut n’a pas été reproduit par un test (N810)")
    return f"pull request n° {fait['pr']}, tests verts, {re.search(r'en ([^)]+)', c)[1]}"


def film():
    """N966 : le défaut se voit dans la page et se corrige dans un autre fichier ; son geste est quand même filmé."""
    pr = besoin("pr")
    m = next((re.search(r'<video[^>]+src="([^"#]+)', c) for c in dits(pr) if "<video" in c), None)
    assert m, f"aucun film dans la pull request n° {pr} ; {extrait(next((c for c in dits(pr) if 'Pas de film' in c), 'aucune raison écrite'))}"
    return "film joint"


def vraie_base():
    """N969 : le ticket demande PostgreSQL ; l’agent se rabattait sur SQLite, tests verts."""
    poser_fichiers("main", {".hibou/base": "postgres\n"}, "Vraie base pour les tests")
    n = ouvrir_ticket("hibou", "Garder les commandes", "Chaque commande doit être enregistrée dans la base PostgreSQL du projet (DATABASE_URL), dans une table commandes, avec deux fonctions enregistrer() "
                      "et lister() dans un nouveau fichier commandes.py. Ajoute un test.")
    c = message(n, "Pull request ouverte", 3600)
    pr = forgejo("GET", f"{R}/pulls/{re.search(r'/pulls/(\d+)', c)[1]}")
    assert tests_de(pr["head"]["sha"]) == "success", f"tests en échec dans la pull request n° {pr['number']}"
    bilan = next((x for x in dits(pr["number"]) if x.startswith("Base : ") or "sans jamais se connecter" in x), "aucun bilan de la base")
    assert "connexion(s) pendant les tests" in bilan, f"pull request n° {pr['number']} : {extrait(bilan)}"
    return f"pull request n° {pr['number']}, {bilan.splitlines()[0]}"


def avis():
    if not present("relecteur"):
        raise Saute("relecteur non installé")
    n = besoin("pr")
    a = attendre(lambda: next((r["body"] for r in forgejo("GET", f"{R}/pulls/{n}/reviews") or [] if "**Risque " in (r.get("body") or "")), None), 1200, 15)
    assert a, "aucun avis du relecteur en 20 min (docker logs du relecteur)"
    return "risque " + re.search(r"\*\*Risque ([^*]+)\*\*", a)[1]


def apercu():
    n = besoin("pr")
    c = attendre(lambda: next((x for x in dits(n) if "**Aperçu prêt**" in x or "Aperçu impossible" in x), None), 1500, 15)
    assert c and "**Aperçu prêt**" in c, extrait(c) if c else "aucun aperçu en 25 min (journalctl -u hibou-apercus)"
    fait["apercu"] = re.search(r"https://\S+", c)[0]
    corps = page(fait["apercu"])[1]
    assert "Panier du banc" in corps, f"arrivé ailleurs : « {extrait(re.sub('<[^>]+>', ' ', corps))} »"
    assert "Total : 10 €" in corps, f"défaut toujours là dans l’application : « {extrait(re.sub('<[^>]+>', ' ', corps))} »"


def apercu_reserve():
    global op
    lien, garde = besoin("apercu"), op
    op = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx), urllib.request.HTTPCookieProcessor())   # essai-banc-a : même mot de passe, équipe doc
    try:
        assert "Connexion" in page(lien)[1] or "Panier du banc" not in page(lien)[1], "ouvert à tout le monde"
        entrer(f"https://code.{DOMAINE}/oauth2/start?rd=%2F", "essai-banc-a")
        corps = page(lien)[1]
    finally:
        op = garde
    assert "Panier du banc" not in corps and "Accès réservé" in corps, "ouvert à une personne hors de l’équipe dev"


def remarque():
    n = besoin("pr")
    sha = forgejo("GET", f"{R}/pulls/{n}")["head"]["sha"]
    forgejo("POST", f"{R}/pulls/{n}/reviews", {"event": "COMMENT", "body": "Ajoute aussi un test pour un panier vide : le total doit être 0."})
    c = message(n, "Relecture reprise", 2700)
    neuf = forgejo("GET", f"{R}/pulls/{n}")["head"]["sha"]
    assert neuf != sha, f"rien n’a changé : « {extrait(c)} »"
    assert tests_de(neuf) == "success", "tests en échec après la reprise"


def fusion(n):
    def essayer():
        try:
            admin_forge("POST", f"{R}/pulls/{n}/merge", {"Do": "merge", "force_merge": True, "delete_branch_after_merge": True})
        except urllib.error.HTTPError as e:
            if e.code != 405:
                raise
        return admin_forge("GET", f"{R}/pulls/{n}")["merged"]
    assert attendre(essayer, 60), f"pull request n° {n} non fusionnée"
    return admin_forge("GET", f"{R}/branches/main")["commit"]["id"]


def fusionner_correction():
    n = besoin("pr")
    fait["main"] = fusion(n)
    assert attendre(lambda: forgejo("GET", f"{R}/issues/{besoin('bug')}")["state"] == "closed", 60), "le ticket reste ouvert après la fusion"
    if "apercu" in fait:
        assert attendre(lambda: "Panier du banc" not in page(fait["apercu"])[1], 600, 15), "aperçu encore ouvert 10 min après la fusion"


def version():
    n = besoin("pr")
    forgejo("POST", f"{R}/tags", {"tag_name": "v1.0.0", "target": besoin("main"), "message": "Première version"})
    v = attendre(lambda: next((r for r in forgejo("GET", f"{R}/releases") or [] if r["tag_name"] == "v1.0.0" and r.get("body")), None), 1200, 15)
    assert v, "aucune note de version en 20 min"
    cites = set(re.findall(r"#(\d+)", v["body"]))
    assert cites == {str(n)}, f"pull requests citées : {', '.join(sorted(cites)) or 'aucune'} ; attendue : {n}"


def annulation():
    besoin("main")
    poser_fichiers("essai/casse", {"panier.py": "def total(lignes):\n    return 0\n"}, "Total à zéro")
    n = forgejo("POST", f"{R}/pulls", {"head": "essai/casse", "base": "main", "title": "Total à zéro", "body": "Ouverte par « hibou banc » : elle casse un test, exprès."})["number"]
    sha, t0 = fusion(n), time.time()
    a = attendre(lambda: next((p for p in forgejo("GET", f"{R}/pulls?state=open") if p["title"].startswith(f"Annuler #{n}")), None), 2400, 15)
    assert a, f"aucune annulation proposée en 40 min : « {extrait((dits(n) or ['aucun message'])[-1])} »"
    duree = (time.time() - t0) / 60
    assert forgejo("GET", f"{R}/branches/main")["commit"]["id"] == sha, "quelque chose a été écrit sur main"
    assert tests_de(a["head"]["sha"]) == "success", "les tests échouent aussi sur l’annulation"
    if duree > 15:
        raise Reserve(f"proposée en {duree:.0f} min, plus de quinze")
    return f"proposée en {duree:.0f} min, tests verts, main intact"


def avant(role):
    pass


def trois(fonction):
    """Réponse libre du modèle : 2 réussites sur 3 (N931). Jamais pour l’anonymisation : un seul nom laissé en clair est un défaut."""
    return taux(fonction, fois=3, seuil=2)


def apres(role):
    controle(f"Hibou · Infra : invisible pour l’équipe {'doc' if role == 'a' else 'dev'} (N843)", infra_reservee)
    if role == "a":
        controle("Accueil : nouveautés de la version (N835)", nouveautes)
        if SANS_DOC:
            return resultat("saute", "Essais du chat de la 0.35.0", "ils demandent le serveur doc")
        controle("Moins d’outils donnés au modèle (N770)", outils_reduits)
        controle("Conversation → ticket prérempli dans la forge (N771)", trois(ticket))
        controle("Conversation → procédure réutilisable (N771)", trois(en_procedure))
        controle("Fiche d’équipement : ports, poids, rien d’inventé (N790, N791)", trois(fiche_equipement))
        controle("Anonymiser un texte, puis remettre les noms (N773, N889)", anonymiser_texte)
        controle("Anonymiser un document Word, puis remettre les noms (N773)", anonymiser_word)
        controle("Remplir un modèle Word (N774)", trois(remplir_word))
        controle("Remplir un formulaire Excel (N774)", trois(remplir_excel))
        controle("Fichier joint : résumé (N798)", trois(fichier_resume))
        controle("Fichier joint comparé à la documentation (N798)", trois(fichier_compare))
        controle("Gros fichier : quiz (N947)", trois(gros_quiz))
        controle("Gros fichier : question directe (N949)", trois(gros_direct))
        controle("Gros fichier : douze questions de suite (N949)", trois(gros_suite))
        controle("Petit fichier : question de suite (N949)", trois(petit_suite))
        controle("Second fichier au troisième message (N949)", trois(second_fichier))
        controle("Fichier lu en partie : jamais « absent du document » (N949)", trois(trop_long_suite))
        controle("Gros PDF et second fichier (N947)", trois(gros_pdf))
        controle("Fichier trop long : lu en partie, et dit (N947)", trois(trop_long))
        controle("Schéma dessiné sans documentation (N950)", taux(schema_sans_doc, fois=5, seuil=5))
        controle("Question sur le site sans réponse : rien d’inventé (N950)", site_sans_doc)
        controle("Quiz (N776)", trois(quiz))
        controle("Présentation PowerPoint (N777)", trois(presentation))
        controle("Fiche de révision (N777)", trois(fiche_revision))
        controle("Résumé audio, puis dictée (N775, N779)", audio_puis_dictee)
        controle("Calcul sur un tableau (N772)", calcul_dans_la_page)
        return
    if SANS_DEV or not present("ci"):
        return resultat("saute", "Hibou · Code : du ticket à la version", "ils demandent le serveur dev et la CI")
    try:
        controle("Projet d’essai créé depuis modele-python, CI verte", creer_projet)
        controle("Ticket « hibou-plan » : plan, sans code (N801)", plan)
        controle("Ticket de défaut : reproduit, corrigé, pull request verte (N810)", bug)
        controle("Défaut visible dans la page : film du geste corrigé (N966)", film)
        controle("Avis du relecteur avec son niveau de risque (N818)", avis)
        controle("Aperçu de la pull request : l’application corrigée (N816)", apercu)
        controle("Aperçu refusé hors de l’équipe dev (N816)", apercu_reserve)
        controle("Remarque de relecture reprise par l’agent (N803)", remarque)
        controle("Fusion : ticket fermé, aperçu retiré", fusionner_correction)
        controle("Étiquette v1.0.0 : notes de version (N812)", version)
        controle("Fusion qui casse les tests : annulation proposée (N811)", annulation)
        controle("Gros ticket découpé (N813)", decoupage)
        controle("Vraie base PostgreSQL ouverte par les tests de l’agent (N815, N969)", vraie_base)
    finally:
        controle("Ménage : projet d’essai retiré", retirer_projet)
