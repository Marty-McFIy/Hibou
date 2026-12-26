import sortie
from commandes import COMMANDES

p = lambda *l: [{"nom": str(i), "adresse": a} for i, a in enumerate(l)]
assert COMMANDES["doublons"](p("b@x", " B@x ", "a@x", "A@X", "c@x", "c@x", "c@x ", "seul@x", "", "", None), []) == 0
r = [l.split() for l in sortie.ecrit]
assert r == [["c@x", "3"], ["a@x", "2"], ["b@x", "2"]] and sortie.ecrit[0] == f"{'c@x':<30} 3", sortie.ecrit
sortie.ecrit.clear()
assert COMMANDES["doublons"](p("a@x", ""), []) == 1 and sortie.ecrit == ["Rien à signaler."]
assert COMMANDES["doublons"]([{"nom": "sans clé"}], []) == 1
noms = [l.split()[0] for l in open("aide.txt", encoding="utf-8") if l.strip()]
assert "doublons" in noms and noms == sorted(noms), noms
