"""Hibou pour LibreOffice (#79) : question posée au chat avec la clé de la personne. Même protocole que panneau/client.js."""
import json, os, re, ssl, time, urllib.error, urllib.request, uuid

DOSSIER = os.path.join(os.environ["APPDATA"], "Hibou") if os.name == "nt" else os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "hibou")
ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Erreur(Exception):
    pass


def reglages():
    """{domaine, consigne, limite, actions} : posés dans l'extension par la forge."""
    with open(os.path.join(ICI, "config.json"), encoding="utf-8") as f:
        return json.load(f)


def consignes(genre, neuves=None):
    """Consignes habituelles de la personne pour ce logiciel ; neuves : les enregistre."""
    f = os.path.join(DOSSIER, f"consignes-{genre}.txt")
    if neuves is not None:
        with open(f, "w", encoding="utf-8") as s:
            s.write(neuves.strip())
    try:
        with open(f, encoding="utf-8") as s:
            return s.read().strip()
    except (OSError, ValueError):
        return ""


class Client:
    def __init__(self, dossier=DOSSIER, chat=None):
        self.r = reglages()
        self.chat = chat or f"https://chat.{self.r['domaine']}"
        try:
            with open(os.path.join(dossier, "libreoffice.cle"), encoding="ascii") as f:
                self.cle = f.read().strip()
            ca = ssl.create_default_context()   # Python de LibreOffice sous Windows : certificat de Hibou donné à part
            ca.load_verify_locations(os.path.join(dossier, "hibou-ca.crt"))
        except (OSError, ValueError):
            raise Erreur(f"Hibou n'est pas relié à ton compte sur ce poste. Lance l'installation : https://accueil.{self.r['domaine']}/integrations/") from None
        # Sans proxy : Hibou est sur le réseau local.
        self.ouvrir = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=ca)).open

    def api(self, chemin, corps=None):
        q = urllib.request.Request(self.chat + chemin, data=None if corps is None else json.dumps(corps).encode(),
                                   headers={"Authorization": f"Bearer {self.cle}", "Content-Type": "application/json"})
        try:
            with self.ouvrir(q, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 401:
                raise Erreur("Ta clé n'est plus acceptée. Relance l'installation depuis la page d'accueil de Hibou.") from None
            raise Erreur(f"Le chat a refusé la demande (erreur {e.code}). Réessaie dans une minute.") from None
        except (OSError, ValueError):
            raise Erreur("Hibou ne répond pas. Vérifie le réseau, puis réessaie.") from None

    def composer(self, demande, texte, consigne=None):
        if not texte:
            return demande
        net = re.sub(r"<(/?)\s*texte\s*>", r"‹\1texte›", texte[:self.r["limite"]], flags=re.I)
        if consigne:   # chaque ligne lue porte une marque : une fausse demande cachée dans le document reste reconnaissable
            net = re.sub(r"^|\r\n|[\r\n\v\u2028\u2029]", "\n│ ", net)[1:]
        return re.sub(r"\{demande\}|\{texte\}", lambda m: demande if m.group() == "{demande}" else net, consigne or self.r["consigne"])

    def demander(self, question, partiel, arrete, forme=None):
        """Texte de la réponse et lien de la conversation ; partiel(texte) au fil de l'eau, arrete() → True pour couper.
        forme : {model, response_format} pour agir dans le document."""
        forme = forme or {"model": "hibou-poste"}
        i, moi = str(uuid.uuid4()), str(uuid.uuid4())
        n = self.api("/api/chat/completions", {
            **forme, "stream": True, "parent_id": None, "session_id": "hibou-poste", "id": i, "messages": [{"role": "user", "content": question}],
            "user_message": {"id": moi, "role": "user", "content": question, "models": [forme["model"]], "timestamp": int(time.time()), "parentId": None, "childrenIds": [i]},
            "background_tasks": {"title_generation": True}})["chat_id"]
        lire = lambda: self.api(f"/api/v1/chats/{n}")["chat"]["history"]["messages"].get(i) or {}
        m, rates = {}, 0
        while not (m.get("done") or m.get("error")):
            time.sleep(0.6)
            if arrete():
                self.api(f"/api/tasks/chat/{n}/stop", {})
                break
            try:
                m, rates = lire(), 0
            except Erreur:   # une lecture ratée n'est pas une réponse perdue
                rates += 1
                if rates > 5:
                    raise
                continue
            partiel(nettoyer(m.get("content")))
        if m.get("done"):
            time.sleep(0.4)   # les sources arrivent juste après la fin
            m = lire()
        if m.get("error"):
            raise Erreur("Hibou n'a pas pu répondre. Réessaie dans une minute.")
        return nettoyer(m.get("content")), f"{self.chat}/c/{n}"


def nettoyer(t):
    return re.sub(r"<details\b.*?(</details>|$)", "", t or "", flags=re.S).strip()


def lisible(md):
    """Réponse sans marques Markdown ; les liens gardent leur adresse."""
    for motif, par in ((r"^\s*```.*\n?", ""), (r"^#{1,6}\s+", ""), (r"\*\*(.+?)\*\*", r"\1"), (r"`([^`\n]+)`", r"\1"), (r"\[([^\]]+)\]\((https?://[^\s)]+)\)", r"\1 (\2)")):
        md = re.sub(motif, par, md, flags=re.M)
    md = re.sub(r"^\|[ \t:|-]+\|\n?", "", md, flags=re.M)   # tableau : une ligne par rangée, colonnes séparées par des tabulations
    md = re.sub(r"^\|(.*)\|[ \t]*$", lambda m: "\t".join(c.strip() for c in m[1].split("|")), md, flags=re.M)
    return md.strip()


def a_poser(md):
    """Texte à mettre dans le document : ni ligne de sources, ni numéros de citation."""
    return lisible(re.sub(r" ?\[\d+(?:\s*,\s*\d+)*\]", "", re.sub(r"\n+Sources : \[[^\n]*$", "", md)))
