# Sécurité

Hibou tourne dans un réseau isolé. Pour signaler une faille, ouvre un avis privé via l’onglet *Security* du dépôt
(« Report a vulnerability ») plutôt qu’une issue publique.

Seule la dernière version publiée reçoit des corrections : mets Hibou à jour avant de signaler.

Ce que Hibou fait pour limiter les risques :

- aucune connexion sortante depuis les VM ; tout entre par un bundle vérifié (SHA-256, versions figées) ;
- secrets du bundle chiffrés (AES-256, PBKDF2), jamais écrits dans les journaux ;
- TLS partout par une autorité interne, connexion unique par Forgejo, ports des serveurs GPU ouverts à forge seulement ;
- conteneurs et services aux droits réduits, fichiers des modèles comparés chaque mois au bundle signé ;
- agents sans droits root, `main` protégée dans tous les dépôts, fusion par une personne, refus d’office des commandes
  dangereuses et de l’affichage des secrets ;
- conversations et fichiers personnels à chaque compte.

Les guides suivis (éditeurs, ANSSI, CNIL, NIST…) et les écarts gardés, avec leur raison : [docs/bonnes-pratiques.md](docs/bonnes-pratiques.md).

Avant une mise en production, ou dès qu’un secret a pu être vu (essai, capture, journal) : lance
`hibou renouveler-secrets` sur l’hôte de forge. Clés d’API, jetons des comptes de service (anciens révoqués),
applications de connexion et secret du webhook sont remplacés partout. Les mots de passe des personnes et la phrase
du bundle se changent à la main. Liste complète : [docs/mise-en-production.md](docs/mise-en-production.md).
