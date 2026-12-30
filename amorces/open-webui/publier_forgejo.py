"""
title: Publier dans Forgejo
author: Hibou
version: 0.6.2
description: Publie un document Markdown dans hibou-docs, lit un document publié ou en propose une nouvelle version, toujours par pull request.
"""
import asyncio, base64, datetime, functools, re
import requests
from pydantic import BaseModel, Field


URL_NUE = re.compile(r"(?<![<(`\[])\bhttps?://[^\s<>()`]+[^\s<>()`.,;:!?]")


# Dossier de publication de chaque gabarit (champ « modele » de l’en-tête) : le site et le runner les attendent là.
DOSSIERS = {"procedure": "procedures", "fiche-technique": "fiches-techniques", "guide-utilisateur": "guides",
             "architecture": "architecture", "decision": "decisions"}


def en_fil(f):
    """Open WebUI 0.14 n’accepte que des méthodes asynchrones. Le travail (appels réseau bloquants) part dans un fil : sinon tout le
    chat attendrait la réponse."""
    @functools.wraps(f)
    async def g(*a, **k):
        return await asyncio.to_thread(f, *a, **k)
    return g


def ailleurs(contenu: str, chemin: str, forge: str) -> str:
    """Page réservée à une équipe : elle s’écrit dans le dépôt de l’équipe, pas ici (N844). Sinon "". Fonction pure, testée par autotest."""
    m = re.match(r"^\ufeff?---\s*\n(.*?)\n(?:---|\.\.\.)\s*\n", contenu, re.S)
    e = re.search(r"^[\x22\x27]?equipes?[\x22\x27]?[ \t]*:(?:[ \t\[\x22\x27]|\n(?=[ \t-])|-[ \t])*(\w[\w.-]*)", m.group(1), re.M) if m else None
    if not e:
        return ""
    chemin = ranger(chemin, contenu)
    return (f"Page réservée à l’équipe {e.group(1)} : je ne la publie pas dans hibou-docs. Copie le document, puis crée le fichier {chemin} dans le dépôt de "
            f"l’équipe et propose-le par une pull request : {forge}/hibou-equipes/{e.group(1).lower()}/_new/main/{chemin.rsplit('/', 1)[0]}?filename={chemin.rsplit('/', 1)[1]}")


def ranger(chemin: str, contenu: str) -> str:
    """Chemin corrigé d’après le gabarit du document : un petit modèle oublie souvent le dossier (docs/x.md)."""
    m = re.match(r"^---\n(.*?)\n---", contenu, re.S)
    gabarit = re.search(r"^modele:\s*([a-z-]+)\s*$", m.group(1), re.M) if m else None
    dossier = DOSSIERS.get(gabarit.group(1)) if gabarit else None
    if not dossier or chemin.startswith(f"docs/{dossier}/"):
        return chemin
    return f"docs/{dossier}/{chemin.rsplit('/', 1)[-1]}"


DEJA = "La même demande vient de partir : sa pull request est déjà ouverte dans hibou-docs, à relire."


def normaliser(md: str) -> str:
    """Règles du runner (markdownlint) qu'un petit modèle oublie : langage et lignes vides autour des blocs de code,
    adresses nues entre chevrons, un seul saut de ligne final. Un bloc de code placé sous une étape numérotée est
    indenté sous elle : sinon la liste s'arrête au bloc et l'étape suivante (« 4. ») est refusée (MD029) et mal
    numérotée sur le site. Le texte lui-même n'est pas touché."""
    sortie, dans_bloc, fermeture, etape, retrait = [], False, "", "", ""
    lignes = md.replace("\r\n", "\n").split("\n")
    for i, l in enumerate(lignes):
        m = re.match(r"^(\s*)(`{3,}|~{3,})(.*)$", l)
        if m and not dans_bloc:
            dans_bloc, fermeture = True, m.group(2)
            retrait = etape if not m.group(1) else ""
            if sortie and sortie[-1].strip():
                sortie.append("")
            sortie.append(retrait + (l if m.group(3).strip() else f"{m.group(1)}{m.group(2)}text"))
            continue
        if m and dans_bloc and m.group(2).startswith(fermeture[0]) and len(m.group(2)) >= len(fermeture) and not m.group(3).strip():
            dans_bloc = False
            sortie.append(retrait + l)
            if i + 1 < len(lignes) and lignes[i + 1].strip():
                sortie.append("")
            continue
        if dans_bloc:
            l = retrait + l if l.strip() else l
        else:
            n = re.match(r"^\d+\.\s+", l)
            if n:
                etape = " " * len(n.group(0))
            elif l.strip() and not l.startswith((" ", "\t")):
                etape = ""
            # Hors code en ligne : les segments entre accents graves restent tels quels.
            l = "`".join(p if k % 2 else URL_NUE.sub(lambda u: f"<{u.group(0)}>", p) for k, p in enumerate(l.split("`")))
            l = l.rstrip() + "  " * bool(re.search(r"\S {2,}$", l))   # MD009 : deux espaces font un saut de ligne, une seule est refusée (N953)
        sortie.append(l)
    return tableaux(espacer("\n".join(sortie))).rstrip("\n") + "\n"


def cellules(l: str) -> list:
    """Cellules d'une ligne de tableau : une barre échappée (\\|) ou dans du code en ligne n'est pas un séparateur."""
    l = l.strip()
    if l.startswith("|"):
        l = l[1:]
    if l.endswith("|") and not l.endswith("\\|"):
        l = l[:-1]
    sortie, cur, code, i = [], "", False, 0
    while i < len(l):
        c = l[i]
        if c == "\\" and i + 1 < len(l):
            cur += l[i:i + 2]; i += 2; continue
        if c == "`":
            code = not code
        if c == "|" and not code:
            sortie.append(cur.strip()); cur = ""
        else:
            cur += "\\|" if c == "|" else c   # GFM coupe aussi dans le code en ligne
        i += 1
    return sortie + [cur.strip()]


def tableaux(md: str) -> str:
    """Tableaux au style « compact » de markdownlint (0.22.0, MD055, MD056, MD060) : barres en début et fin, une espace
    de chaque côté des cellules, séparateurs « --- » (deux-points d'alignement gardés), autant de cellules que l'en-tête.
    Un modèle écrit souvent « |a|b| » : la CI refusait alors la pull request. Hors blocs de code."""
    lignes, dans_bloc, i = md.split("\n"), False, 0
    sep = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
    while i < len(lignes):
        l = lignes[i]
        if re.match(r"^\s*(`{3,}|~{3,})", l):
            dans_bloc = not dans_bloc
        elif not dans_bloc and "|" in l and i + 1 < len(lignes) and "|" in lignes[i + 1] and sep.match(lignes[i + 1]) \
                and "-" in lignes[i + 1]:
            entete = cellules(l)
            n = len(entete)
            def ligne(c):
                c = (c + [""] * n)[:n] if len(c) < n else c[:n - 1] + [" | ".join(c[n - 1:])] if len(c) > n else c
                return "|" + "|".join(f" {x} " if x else " " for x in c) + "|"   # cellule vide : une seule espace
            al = [(":" if s.startswith(":") else "") + "---" + (":" if s.endswith(":") and len(s) > 1 else "")
                  for s in cellules(lignes[i + 1])]
            al = (al + ["---"] * n)[:n]
            lignes[i], lignes[i + 1] = ligne(entete), "| " + " | ".join(al) + " |"
            j = i + 2
            while j < len(lignes) and lignes[j].strip() and "|" in lignes[j]:
                lignes[j] = ligne(cellules(lignes[j])); j += 1
            if i > 0 and lignes[i - 1].strip():
                lignes.insert(i, ""); j += 1   # MD058 : lignes vides autour du tableau
            if j < len(lignes) and lignes[j].strip():
                lignes.insert(j, "")
            i = j
            continue
        i += 1
    return "\n".join(lignes)


def espacer(md: str) -> str:
    """Titres et listes au goût de markdownlint (0.14.0) : puce « - » suivie d'un espace (MD004, MD030), sous-liste à puces
    indentée de 2 (MD007), lignes vides autour des titres (MD022) et des listes (MD032). Hors blocs de code et tableaux."""
    sortie, dans_bloc, prec_liste = [], False, False
    puce = re.compile(r"^(\s*)([*+-]|\d+[.)])\s+(?=\S)")
    for l in md.split("\n"):
        if re.match(r"^\s*(`{3,}|~{3,})", l):
            dans_bloc = not dans_bloc
            sortie.append(l); prec_liste = False
            continue
        if dans_bloc:
            sortie.append(l); continue
        m = puce.match(l)
        if m and not re.match(r"^\s*[*+-]\s*[*+-]\s*[*+-]\s*$", l):   # pas une ligne de séparation « * * * »
            retrait, marque = m.group(1), m.group(2)
            if marque in "*+":
                marque = "-"
            if marque == "-" and len(retrait) >= 4 and len(retrait) % 4 == 0 and not (sortie and re.match(r"^\s*\d+[.)] ", next(
                    (x for x in reversed(sortie) if x.strip() and len(x) - len(x.lstrip()) < len(retrait)), ""))):
                retrait = " " * (len(retrait) // 2)   # sous-liste d'une liste à puces : 4 → 2
            if not prec_liste and sortie and sortie[-1].strip() and not sortie[-1].startswith((" ", "\t")):
                sortie.append("")
            sortie.append(f"{retrait}{marque} " + l[m.end():]); prec_liste = True
            continue
        if re.match(r"^#{1,6}\s", l):
            if sortie and sortie[-1].strip():
                sortie.append("")
            sortie.append(l); sortie.append(""); prec_liste = False
            continue
        if prec_liste and l.strip() and not l.startswith((" ", "\t")):
            sortie.append("")   # fin de liste sans ligne vide
        if not l.strip():
            prec_liste = False   # la ligne vide ferme déjà la liste
            if sortie and not sortie[-1].strip():
                continue   # une seule ligne vide de suite (MD012)
        sortie.append(l)
        if l.strip():
            prec_liste = prec_liste and l.startswith((" ", "\t"))
    return "\n".join(sortie)


class Tools:
    class Valves(BaseModel):
        forgejo_url: str = Field("https://forge.hibou.lan", description="Adresse de Forgejo.")
        depot: str = Field("hibou/hibou-docs", description="Dépôt cible, organisation/nom.")
        jeton: str = Field("", description="Jeton du compte hibou-redac (donné par « hibou configurer »).")

    def __init__(self):
        self.valves = self.Valves()

    def _api(self, methode, chemin, **kw):
        r = requests.request(methode, f"{self.valves.forgejo_url}/api/v1/repos/{self.valves.depot}{chemin}",
                             headers={"Authorization": f"token {self.valves.jeton}"}, timeout=30, **kw)
        r.raise_for_status()
        return r.json() if r.content else {}

    @en_fil
    def publier_document(self, titre: str, chemin: str, contenu: str, __user__: dict = {}) -> str:
        """
        Publie un document Markdown dans Forgejo et ouvre une pull request à relire.
        :param titre: Titre du document, utilisé pour la pull request.
        :param chemin: Chemin du fichier dans le dépôt, sous docs/, terminé par .md (ex. docs/procedures/sauvegarde-forgejo.md).
        :param contenu: Le document Markdown complet, en-tête YAML compris.
        :return: L’adresse de la pull request, ou ce qu’il faut corriger.
        """
        if not self.valves.jeton:
            return "Aucun jeton configuré. Renseigne-le dans les réglages de l’outil."
        if not re.fullmatch(r"docs/[a-z0-9][a-z0-9/_-]*\.md", chemin) or ".." in chemin:
            return "Chemin refusé. Utilise docs/<dossier>/<nom-en-minuscules>.md, sans espace ni accent."
        contenu = normaliser(contenu)
        if not contenu.startswith("---"):
            return "Le document doit commencer par son en-tête YAML (modele, titre)."
        if ailleurs(contenu, chemin, self.valves.forgejo_url):
            return ailleurs(contenu, chemin, self.valves.forgejo_url)
        chemin = ranger(chemin, contenu)
        if "<!--" in contenu:  # gabarit renvoyé tel quel : le runner le refuserait, autant le dire avant d’ouvrir la PR
            return "Le document contient encore des consignes du template (<!-- … -->). Remplace chacune par le contenu, puis publie à nouveau."
        auteur = (__user__ or {}).get("name") or "inconnu"
        courriel = (__user__ or {}).get("email") or ""
        # Une branche par personne (redaction/<personne>/…) ; le site docs montre tout ce qui est fusionné dans main.
        branche, creee = self._branche(chemin, courriel, auteur), False
        try:
            self._api("POST", "/branches", json={"new_branch_name": branche, "old_branch_name": "main"})
            creee = True
            self._api("POST", f"/contents/{chemin}", json={
                "branch": branche, "message": f"Rédaction : {titre}",
                **({"author": {"name": auteur, "email": courriel}} if courriel else {}),
                "content": base64.b64encode(contenu.encode()).decode()})
            pr = self._api("POST", "/pulls", json={
                "head": branche, "base": "main", "title": titre,
                "body": f"Demandé par {auteur}" + (f" ({courriel})" if courriel else "") + ", rédigé avec Hibou. Le runner vérifie le style, les sections et les schémas."})
        except requests.HTTPError as e:
            if self._deja(branche, creee):
                return DEJA
            existe = False
            if e.response is not None and e.response.status_code == 422:   # 422 : fichier déjà là, ou autre refus (à dire tel quel)
                try:
                    existe = bool(self._api("GET", f"/contents/{chemin}?ref=main"))
                except requests.HTTPError:
                    pass
            if not existe:
                detail = (e.response.text[:200] if e.response is not None else str(e)).strip()
                return f"Forgejo a refusé la publication de {chemin} ({detail}). Vérifie le jeton et le dépôt dans les réglages de l’outil."
            return "Ce fichier existe déjà : lis-le avec lire_document, puis propose une nouvelle version avec mettre_a_jour_document."
        return f"J’ai ouvert la pull request : {pr.get('html_url')} (document : {chemin})"

    def _branche(self, chemin, courriel, auteur, prefixe=""):
        personne = re.sub(r"[^a-z0-9-]", "-", (courriel.split("@")[0] or auteur).lower()).strip("-")[:30] or "inconnu"
        return f"redaction/{personne}/{prefixe}" + re.sub(r"[^a-z0-9-]", "-", chemin[5:-3])[:50].rstrip("-") + datetime.datetime.now().strftime("-%Y%m%d%H%M%S")

    def _deja(self, branche, creee):
        """Après un refus. Branche créée ici : retirée, elle resterait vide dans hibou-docs. Sinon : vrai si elle porte déjà une autre proposition, que l’effacer fermerait (N952)."""
        try:
            return bool(self._api("DELETE" if creee else "GET", "/branches/" + requests.utils.quote(branche, safe=""))) and not creee
        except requests.RequestException:
            return False

    @en_fil
    def lire_document(self, chemin: str) -> str:
        """
        Lit un document déjà publié dans la documentation (branche main de hibou-docs), pour le relire ou le mettre à jour.
        :param chemin: Chemin du fichier dans le dépôt, sous docs/, terminé par .md (ex. docs/procedures/sauvegarde-forgejo.md).
        :return: Le contenu Markdown du document, ou la raison de l’échec.
        """
        if not re.fullmatch(r"docs/[a-z0-9][a-z0-9/_-]*\.md", chemin) or ".." in chemin:
            return "Chemin refusé. Utilise docs/<dossier>/<nom-en-minuscules>.md."
        try:
            r = self._api("GET", f"/contents/{chemin}?ref=main")
        except requests.HTTPError as e:
            if e.response is not None and e.response.status_code == 404:
                return "Ce document n’existe pas dans la documentation publiée."
            return f"Forgejo a refusé la lecture ({e})."
        return base64.b64decode(r.get("content", "")).decode()

    @en_fil
    def mettre_a_jour_document(self, titre: str, chemin: str, contenu: str, resume: str = "", __user__: dict = {}) -> str:
        """
        Propose une nouvelle version d’un document déjà publié, par une pull request à relire. Lis-le d’abord avec lire_document.
        :param titre: Titre du document.
        :param chemin: Chemin du fichier existant, sous docs/, terminé par .md.
        :param contenu: Le document Markdown complet, en-tête YAML compris, dans sa nouvelle version.
        :param resume: Ce qui change, en une ou deux phrases.
        :return: L’adresse de la pull request, ou ce qu’il faut corriger.
        """
        if not self.valves.jeton:
            return "Aucun jeton configuré. Renseigne-le dans les réglages de l’outil."
        if not re.fullmatch(r"docs/[a-z0-9][a-z0-9/_-]*\.md", chemin) or ".." in chemin:
            return "Chemin refusé. Utilise docs/<dossier>/<nom-en-minuscules>.md."
        contenu = normaliser(contenu)
        if ailleurs(contenu, chemin, self.valves.forgejo_url):
            return ailleurs(contenu, chemin, self.valves.forgejo_url)
        if "<!--" in contenu:
            return "Le document contient encore des consignes du template (<!-- … -->). Remplace chacune par le contenu, puis propose à nouveau."
        auteur = (__user__ or {}).get("name") or "inconnu"
        courriel = (__user__ or {}).get("email") or ""
        branche, creee = self._branche(chemin, courriel, auteur, "maj-"), False
        try:
            actuel = self._api("GET", f"/contents/{chemin}?ref=main")
        except requests.HTTPError:
            return "Ce document n’existe pas encore : publie-le comme un nouveau document."
        if not contenu.startswith("---") and base64.b64decode(actuel.get("content") or "").startswith(b"---"):   # une page publiée sans en-tête peut le rester (N971)
            return "Le document doit commencer par son en-tête YAML (modele, titre)."
        try:
            self._api("POST", "/branches", json={"new_branch_name": branche, "old_branch_name": "main"})
            creee = True
            self._api("PUT", f"/contents/{chemin}", json={
                "branch": branche, "sha": actuel.get("sha"), "message": f"Mise à jour : {titre}",
                "content": base64.b64encode(contenu.encode()).decode(),
                **({"author": {"name": auteur, "email": courriel}} if courriel else {})})
            pr = self._api("POST", "/pulls", json={
                "head": branche, "base": "main", "title": f"Mise à jour : {titre}",
                "body": (resume + "\n\n" if resume else "") + f"Demandé par {auteur}" + (f" ({courriel})" if courriel else "")
                        + ", rédigé avec Hibou. Le runner vérifie le style, les sections et les schémas."})
        except requests.HTTPError as e:
            if self._deja(branche, creee):
                return DEJA
            return f"Forgejo a refusé la mise à jour ({e}). Vérifie le jeton et le dépôt dans les réglages de l’outil."
        return f"J’ai ouvert la pull request de mise à jour : {pr.get('html_url')}"
