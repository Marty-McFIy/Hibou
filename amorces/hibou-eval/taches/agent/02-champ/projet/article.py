"""Un article du stock."""
from dataclasses import dataclass


@dataclass
class Article:
    code: str
    nom: str
    quantite: int = 0
    emplacement: str = ""

    def fiche(self):
        lignes = [f"{self.code} : {self.nom}", f"Quantité : {self.quantite}"]
        if self.emplacement:
            lignes.append(f"Emplacement : {self.emplacement}")
        return "\n".join(lignes)
