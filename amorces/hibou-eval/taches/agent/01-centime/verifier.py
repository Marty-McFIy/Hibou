from devis import avec_remise, resume
from facture import total, tva
from outils.montants import afficher, arrondir

assert total([(1, 1.005)] * 3) == 3.03, total([(1, 1.005)] * 3)
assert arrondir(2.675) == 2.68 and arrondir(0.125) == 0.13 and arrondir(1.0049) == 1.0 and arrondir(0) == 0
assert arrondir(-1.005) in (-1.01, -1.0) and arrondir(3.14159, 3) == 3.142 and isinstance(arrondir(1.005), float)
assert tva(10.05, 5) == 0.5 and tva(20.1, 5) == 1.01 and avec_remise(2.01, 50) == 1.01
assert afficher(1234.5) == "1 234,50 €" and afficher(1.005) == "1,01 €" and resume(2.01, 50).endswith("1,01 €")
