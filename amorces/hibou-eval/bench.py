"""Hibou bench (0.22.0) : banc d'essai des performances, lancé sur forge par « hibou bench ».

Distinct de « hibou essai » (tout marche-t-il ?) et de « hibou evaluer » (les réponses sont-elles bonnes ?) : ici, combien de
temps et quelle charge. Pour chaque modèle de chat servi sur doc et dev :
  - lecture du prompt et génération (tokens/s), temps du premier token, à 4k, 32k, 128k et près du contexte maximal ;
  - contexte réellement servi (repli éventuel au démarrage) ;
  - mémoire des cartes occupée (lue sur l'exportateur, rien n'est bridé).
Puis l'aiguillage du renfort (dev libre → dev ; dev occupé → doc) et la recherche dans les documents (temps et justesse sur
un petit jeu fixe). Sortie : JSON, rapport Markdown, métriques Prometheus, historique pour comparer d'une fois à l'autre.
Bibliothèque standard seulement.
"""
import argparse, json, os, random, re, threading, time, urllib.error, urllib.request

TEXTE = ("Le serveur forge héberge Forgejo, le chat et la supervision ; chaque nuit, une sauvegarde part vers le stockage "
         "dédié et un essai de restauration a lieu le premier dimanche du mois. ")
PASSAGES = [
    ("sauvegarde", "La sauvegarde nocturne de forge part à 1 h vers le stockage de sauvegarde ; l'alerte SauvegardeEnRetard prévient si elle manque."),
    ("vpn", "Pour se connecter à distance, on utilise le VPN WireGuard ; le profil se télécharge depuis la page d'accueil."),
    ("imprimante", "L'imprimante du deuxième étage se réinstalle avec le pilote universel ; le bac 2 contient le papier A3."),
    ("mots-de-passe", "Les mots de passe font au moins 12 caractères ; un gestionnaire de mots de passe est fourni à chacun."),
    ("conges", "Les demandes de congés se font dans l'outil RH au moins deux semaines avant ; le responsable valide."),
    ("gpu", "Les cartes graphiques du serveur doc servent au modèle de langue ; la plus petite sert à la recherche documentaire."),
]
QUESTIONS = [("À quelle heure part la sauvegarde de forge ?", "sauvegarde"), ("Comment me connecter depuis chez moi ?", "vpn"),
             ("Où mettre du papier A3 ?", "imprimante"), ("Quelle longueur pour un mot de passe ?", "mots-de-passe"),
             ("Combien de temps à l'avance demander ses congés ?", "conges"), ("À quoi servent les cartes graphiques de doc ?", "gpu")]


def http(url, corps=None, cle="", delai=1800):
    r = urllib.request.Request(url, data=json.dumps(corps).encode() if corps is not None else None,
                               headers={"Authorization": f"Bearer {cle}", "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=delai) as f:
        brut = f.read()
    return json.loads(brut) if brut[:1] in (b"{", b"[") else brut.decode()


def memoire(ip):
    """(occupée, totale) en octets, toutes cartes de la VM, d'après l'exportateur nvidia (port 9835)."""
    try:
        t = http(f"http://{ip}:9835/metrics", delai=10)
    except Exception:  # noqa: BLE001
        return None, None
    som = lambda n: sum(float(m) for m in re.findall(rf"^{n}{{[^}}]*}} ([0-9.e+]+)$", t, re.M)) or None
    return som("nvidia_smi_memory_used_bytes"), som("nvidia_smi_memory_total_bytes")


def compteurs(url):
    """Aiguillage du renfort lu sur les métriques de doc : {vers: nombre}."""
    try:
        t = http(f"{url}/metrics", delai=10)
    except Exception:  # noqa: BLE001
        return {}
    return {v: float(n) for v, n in re.findall(r'^hibou_llm_routage_total{[^}]*vers="(\w+)"[^}]*} ([0-9.e+]+)$', t, re.M)}


def prompt(n_tokens):
    """Texte d'environ n_tokens (≈ 4 caractères par token pour ce texte), préfixé d'un nombre au hasard : pas de cache."""
    rep = TEXTE * (n_tokens * 4 // len(TEXTE) + 1)
    return f"[{random.randint(0, 10**9)}] " + rep[: n_tokens * 4] + "\n\nEn une phrase : que se passe-t-il chaque nuit ?"


def demande(url, cle, modele, texte, sortie=96):
    t0 = time.time()
    d = http(f"{url}/v1/chat/completions", {"model": modele, "max_tokens": sortie, "temperature": 0,
                                           "chat_template_kwargs": {"enable_thinking": False},
                                           "messages": [{"role": "user", "content": texte}]}, cle)
    t = d.get("timings") or {}
    return {"secondes": round(time.time() - t0, 1), "prompt_tokens": (d.get("usage") or {}).get("prompt_tokens"),
            "lecture_tps": round(t.get("prompt_per_second") or 0, 1), "generation_tps": round(t.get("predicted_per_second") or 0, 1),
            "premier_token_s": round((t.get("prompt_ms") or 0) / 1000, 2)}


def contexte_reel(url, cle, modele):
    try:
        p = http(f"{url}/upstream/{modele}/props", cle=cle, delai=900)
        return int(p.get("n_ctx") or (p.get("default_generation_settings") or {}).get("n_ctx") or 0) or None
    except Exception:  # noqa: BLE001
        return None


def banc_modele(serveur, url, ip, cle, modele, ctx):
    res = {"serveur": serveur, "modele": modele, "contexte_prevu": ctx, "contexte_reel": contexte_reel(url, cle, modele), "mesures": []}
    c = res["contexte_reel"] or ctx
    tailles = sorted({t for t in (4096, 32768, 131072, int(c * 0.85)) if t <= c * 0.9})
    pic = 0
    for n in tailles:
        try:
            m = demande(url, cle, modele, prompt(n))
        except Exception as e:  # noqa: BLE001
            m = {"erreur": f"{type(e).__name__} {str(e)[:120]}"}
        m["taille"] = n
        occ, tot = memoire(ip)
        if occ:
            pic = max(pic, occ); res["memoire_totale"] = tot
        res["mesures"].append(m)
        print(f"  {serveur} {modele} {n // 1024}k : {m}", flush=True)
    res["memoire_pic"] = pic or None
    return res


def banc_renfort(doc, dev, cle, modele):
    """Cas 1 : dev libre → la demande Hibou va sur dev. Cas 2 : dev occupé (longue demande directe) → elle reste sur doc."""
    cas = {}
    avant = compteurs(doc)
    demande(doc, cle, modele, "Réponds juste : prêt.", 8)
    apres = compteurs(doc)
    cas["dev_libre_vers_dev"] = apres.get("dev", 0) > avant.get("dev", 0)
    occupe = threading.Thread(target=lambda: demande(dev, cle, modele, prompt(2000) + " Développe longuement.", 1500), daemon=True)
    occupe.start(); time.sleep(4)
    avant = compteurs(doc)
    demande(doc, cle, modele, "Réponds juste : prêt.", 8)
    apres = compteurs(doc)
    cas["dev_occupe_vers_doc"] = apres.get("doc", 0) > avant.get("doc", 0)
    occupe.join(900)
    return cas


def banc_recherche(doc, cle, emb, rer):
    def vec(textes):
        d = http(f"{doc}/v1/embeddings", {"model": emb, "input": textes}, cle, 300)
        return [x["embedding"] for x in sorted(d["data"], key=lambda x: x["index"])]
    cos = lambda a, b: sum(x * y for x, y in zip(a, b)) / ((sum(x * x for x in a) ** 0.5) * (sum(y * y for y in b) ** 0.5) or 1)
    t0 = time.time()
    vp, vq = vec([p for _, p in PASSAGES]), vec([q for q, _ in QUESTIONS])
    justes = sum(1 for (q, cible), v in zip(QUESTIONS, vq) if PASSAGES[max(range(len(vp)), key=lambda i: cos(v, vp[i]))][0] == cible)
    res = {"embeddings_s": round(time.time() - t0, 2), "justes": justes, "total": len(QUESTIONS)}
    if rer:
        t0, j = time.time(), 0
        for q, cible in QUESTIONS:
            d = http(f"{doc}/v1/rerank", {"model": rer, "query": q, "documents": [p for _, p in PASSAGES]}, cle, 300)
            meilleur = max(d.get("results") or [], key=lambda x: x.get("relevance_score", 0), default={})
            j += PASSAGES[meilleur.get("index", 0)][0] == cible
        res.update(reranker_s=round(time.time() - t0, 2), reranker_justes=j)
    return res


def prom(r):
    L = []
    e = lambda n, v, **k: L.append(n + "{" + ",".join(f'{a}="{b}"' for a, b in k.items()) + "} " + str(v)) if v is not None else None
    for m in r["modeles"]:
        e("hibou_bench_contexte_reel", m["contexte_reel"], serveur=m["serveur"], modele=m["modele"])
        e("hibou_bench_memoire_pic_octets", m.get("memoire_pic"), serveur=m["serveur"], modele=m["modele"])
        for x in m["mesures"]:
            if "erreur" in x:
                continue
            k = dict(serveur=m["serveur"], modele=m["modele"], taille=f"{x['taille'] // 1024}k")
            e("hibou_bench_lecture_tps", x["lecture_tps"], **k); e("hibou_bench_generation_tps", x["generation_tps"], **k)
            e("hibou_bench_premier_token_secondes", x["premier_token_s"], **k)
    for c, ok in (r.get("renfort") or {}).items():
        e("hibou_bench_renfort_ok", int(ok), cas=c)
    if r.get("recherche"):
        e("hibou_bench_recherche_justes_ratio", round(r["recherche"]["justes"] / r["recherche"]["total"], 2))
        e("hibou_bench_recherche_secondes", r["recherche"]["embeddings_s"])
    e("hibou_bench_timestamp", int(time.time()))
    return "\n".join(L) + "\n"


def rapport(r, precedent):
    lignes = [f"Banc d'essai du {r['date']} (Hibou {r['version']}).", "",
              "| Serveur | Modèle | Contexte servi | Taille | Lecture (tok/s) | Génération (tok/s) | Premier token (s) | Mémoire des cartes |",
              "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for m in r["modeles"]:
        mem = f"{m['memoire_pic'] / 2**30:.1f} / {m['memoire_totale'] / 2**30:.1f} Go" if m.get("memoire_pic") and m.get("memoire_totale") else "?"
        ctx = f"{(m['contexte_reel'] or 0) // 1024}k" + ("" if not m["contexte_reel"] or m["contexte_reel"] >= m["contexte_prevu"]
                                                           else f" (repli, prévu {m['contexte_prevu'] // 1024}k)")
        for x in m["mesures"]:
            if "erreur" in x:
                lignes.append(f"| {m['serveur']} | {m['modele']} | {ctx} | {x['taille'] // 1024}k | échec : {x['erreur']} | | | {mem} |")
            else:
                lignes.append(f"| {m['serveur']} | {m['modele']} | {ctx} | {x['taille'] // 1024}k | {x['lecture_tps']} | "
                              f"{x['generation_tps']} | {x['premier_token_s']} | {mem} |")
    if r.get("renfort") is not None:
        lignes += ["", "Renfort : " + ("aucun (doc et dev ne servent pas le même modèle)" if not r["renfort"] else
                   ", ".join(f"{'dev libre → dev' if c == 'dev_libre_vers_dev' else 'dev occupé → doc'} {'oui' if ok else 'NON'}"
                             for c, ok in r["renfort"].items()))]
    if r.get("recherche"):
        q = r["recherche"]
        lignes += ["", f"Recherche dans les documents : {q['justes']}/{q['total']} justes en {q['embeddings_s']} s"
                   + (f" ; reranker {q['reranker_justes']}/{q['total']} en {q['reranker_s']} s" if "reranker_s" in q else "") + "."]
    if precedent:
        lignes += ["", f"Comparaison avec le banc du {precedent['date']} (génération à 4k, tokens/s) :"]
        avant = {(m["serveur"], m["modele"]): next((x.get("generation_tps") for x in m["mesures"] if x["taille"] == 4096), None)
                 for m in precedent["modeles"]}
        for m in r["modeles"]:
            maint = next((x.get("generation_tps") for x in m["mesures"] if x["taille"] == 4096), None)
            av = avant.get((m["serveur"], m["modele"]))
            lignes.append(f"- {m['serveur']} {m['modele']} : {av if av is not None else '—'} → {maint if maint is not None else '—'}")
    return "\n".join(lignes) + "\n"


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--serveurs", required=True, help="JSON : [{serveur, url, ip, modeles: {nom: contexte}}]")
    a.add_argument("--cle-fichier", required=True)
    a.add_argument("--renfort", default="", help="modèle partagé par doc et dev, vide sinon")
    a.add_argument("--embeddings", default=""); a.add_argument("--reranker", default="")
    a.add_argument("--version", default=""); a.add_argument("--dossier", required=True); a.add_argument("--metriques", required=True)
    o = a.parse_args()
    cle = open(o.cle_fichier).read().strip()
    serveurs = json.loads(o.serveurs)
    r = {"date": time.strftime("%Y-%m-%d %H:%M"), "version": o.version, "modeles": []}
    for s in serveurs:
        for modele, ctx in s["modeles"].items():
            r["modeles"].append(banc_modele(s["serveur"], s["url"], s["ip"], cle, modele, ctx))
    urls = {s["serveur"]: s["url"] for s in serveurs}
    if "doc" in urls and "dev" in urls:
        r["renfort"] = banc_renfort(urls["doc"], urls["dev"], cle, o.renfort) if o.renfort else {}
    if "doc" in urls and o.embeddings:
        try:
            r["recherche"] = banc_recherche(urls["doc"], cle, o.embeddings, o.reranker)
        except Exception as e:  # noqa: BLE001
            print(f"  recherche : {type(e).__name__} {e}", flush=True)
    os.makedirs(o.dossier, exist_ok=True)
    hist = os.path.join(o.dossier, "historique.json")
    historique = json.load(open(hist)) if os.path.exists(hist) else []
    texte = rapport(r, historique[-1] if historique else None)
    historique = (historique + [r])[-50:]
    json.dump(historique, open(hist, "w"), ensure_ascii=False, indent=1)
    open(os.path.join(o.dossier, "rapport.md"), "w").write(texte)
    tmp = o.metriques + ".tmp"; open(tmp, "w").write(prom(r)); os.chmod(tmp, 0o644); os.replace(tmp, o.metriques)
    print(texte)


if __name__ == "__main__":
    if os.environ.get("HIBOU_AUTOTEST"):
        r = {"date": "d", "version": "v", "modeles": [{"serveur": "doc", "modele": "m", "contexte_prevu": 262144, "contexte_reel": 131072,
             "memoire_pic": 2**30 * 20, "memoire_totale": 2**30 * 32,
             "mesures": [{"taille": 4096, "lecture_tps": 900.0, "generation_tps": 40.0, "premier_token_s": 4.5}]}],
             "renfort": {"dev_libre_vers_dev": True, "dev_occupe_vers_doc": False}, "recherche": {"justes": 5, "total": 6, "embeddings_s": 0.4}}
        t = rapport(r, r)
        assert "128k (repli, prévu 256k)" in t and "dev occupé → doc NON" in t and "5/6" in t and "40.0 → 40.0" in t, t
        p = prom(r)
        assert 'hibou_bench_generation_tps{serveur="doc",modele="m",taille="4k"} 40.0' in p and "hibou_bench_renfort_ok" in p, p
        assert 4000 < len(prompt(1024)) < 4200
        print("bench : autotest réussi")
    else:
        main()
