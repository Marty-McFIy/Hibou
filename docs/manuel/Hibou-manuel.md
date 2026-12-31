---
title: "Manuel Hibou"
subtitle: "Démarrer, utiliser, administrer, dépanner"
version: "0.35.0"
date: "25/12/2026"
---

<!--
Où ranger ce que tu ajoutes (une information n'est écrite qu'à un seul endroit, les autres y renvoient) :
- Partie A, Démarrer : ce qu'on fait une seule fois, jusqu'à une installation contrôlée.
- Partie B, Utiliser au quotidien : ce que fait l'équipe. Aucune commande de serveur ici.
- Partie C, Administrer : ce que fait l'administrateur une fois Hibou en service.
- Partie D, Dépanner : partir du symptôme.
- Annexes : listes, tableaux longs, cas particuliers. Une commande nouvelle va dans l'annexe G, un réglage aussi.
Comment l'écrire :
- « # 6. Titre », puis « *Pour qui.* Une phrase d'accroche. » : construire-pdf.py en fait l'ouverture du chapitre et refuse un chapitre sans elle.
- Un titre commence par un verbe quand il y a quelque chose à faire. Une liste numérotée est une suite d'étapes, dans l'ordre.
- Juste avant une commande, l'endroit où la lancer : « **Sur l’hôte de forge :** ». Pas de commentaire dans le bloc si une phrase suffit.
- Trois encadrés, pas un de plus : « > **Conseil.** », « > **À savoir.** », « > **Attention.** ». Un par page au plus.
- Un renvoi s'écrit « chapitre 8 » ou « annexe C », sans lien : le PDF fait le lien et refuse un renvoi sans cible.
- Une capture seulement si elle montre ce que le texte ne dit pas ; en thème Brume, densité 4 (docs/captures/README.md).
-->

# 1. Découvrir Hibou

*Pour tout le monde.* Hibou installe deux IA sur tes propres serveurs, dans un réseau sans Internet. Rien de ce que tu écris n’en sort.

## Ce que fait Hibou

- **L’IA de documentation** répond à tes questions avec ses sources, rédige procédures, fiches et guides, les exporte en Word, PDF,
  PowerPoint ou Excel, et les propose à la relecture.
- **L’IA de développement** donne à chaque développeur un agent qui écrit le code sur une branche, le teste et ouvre la pull
  request. Elle complète aussi le code dans l’éditeur.

Autour des deux IA : une forge pour les dépôts et les tickets, une relecture automatique, un site de documentation, une seule
connexion pour tout, la supervision et une sauvegarde chaque nuit.

> **À savoir.** Les IA proposent, une personne décide. Aucun document ni aucun code n’est publié sans qu’une personne l’ait fusionné.

## Par où commencer

| Tu veux… | Va à |
| --- | --- |
| te servir de Hibou, il est déjà installé | chapitre 5, puis chapitre 6 |
| écrire ou publier un document | chapitre 7 et chapitre 8 |
| développer avec l’agent | chapitre 9 |
| installer Hibou | chapitre 2, puis dans l’ordre jusqu’au chapitre 4 |
| gérer les personnes, les sauvegardes, les mises à jour | partie C, à partir du chapitre 11 |
| réparer quelque chose | chapitre 18 |
| retrouver une commande | annexe G |

## Comment c’est fait

![Machine connectée, bundle, puis forge, doc et dev dans le réseau isolé](../images/architecture.svg)

Hibou, ce sont trois machines virtuelles sur Proxmox :

- **forge** porte toutes les applications. C’est la seule porte d’entrée ; elle tourne sur n’importe quel nœud et sert aussi le DNS du
  domaine et l’heure au réseau isolé.
- **doc** fait tourner le modèle de rédaction, sur ses cartes NVIDIA.
- **dev** fait tourner le modèle de code, sur les siennes.

doc et dev sont facultatives : installe les deux ou une seule, sur le même hôte ou sur deux. Elles ne répondent qu’à forge.

Aucune de ces machines ne va sur Internet. Tout arrive par un **bundle** : un dossier préparé sur une machine connectée, aux versions
figées, dont chaque fichier est vérifié.

## Les noms et les adresses

`<domaine>` est le nom choisi à l’installation, `hibou.lan` par défaut.

| Service | À quoi il sert | Adresse |
| --- | --- | --- |
| Accueil | ton point de départ, installation du poste, administration | `<domaine>` |
| Espace de travail | chat et agent de code dans une seule page | `<domaine>/espace/` |
| Chat (Open WebUI) | poser une question, rédiger | `chat.<domaine>` |
| Agent de code (OpenCode) | développer, une instance par personne | `code.<domaine>` |
| Forge (Forgejo) | dépôts, tickets, pull requests | `forge.<domaine>` |
| HibouFactory | dépôt de paquets et d’images, dans la forge | `forge.<domaine>/hibou/-/packages` |
| Documentation | pages relues et publiées | `docs.<domaine>` |
| Supervision (Grafana) | tableaux de suivi | `supervision.<domaine>` |
| Alertes (ntfy) | notifications | `alertes.<domaine>` |

Si `<domaine>` est aussi celui de ton Active Directory, l’accueil et l’espace de travail sont à `accueil.<domaine>`.

| Mot | Ce qu’il veut dire dans ce manuel |
| --- | --- |
| **Hôte** | un serveur Proxmox. « L’hôte de forge » est celui qui porte la VM forge |
| **Bundle** | le dossier d’installation : paquets, images, modèles, miroir, secrets chiffrés |
| **HibouFactory** | le dépôt de paquets de la forge : pip, npm, Maven, images Docker… servis à la place d’Internet |
| **Miroir** | ce qui remplit HibouFactory : les listes `miroir.d/` et les paquets apportés par le bundle |
| **Relecteur** | l’avis automatique sur chaque pull request, par le compte `hibou-relecteur` |
| **Runner** | ce qui lance les tests et les contrôles à chaque pull request |

# Partie A — Démarrer

Du choix des serveurs à une installation contrôlée. À faire une seule fois, dans l’ordre.

# 2. Choisir le matériel

*Pour l’administrateur.* Un hôte Proxmox suffit. Une carte NVIDIA de 4 Go permet de commencer ; la mémoire de la carte décide du modèle.

## Prévoir les serveurs

| Serveur | Où | Minimum | Conseillé |
| --- | --- | --- | --- |
| `forge` | un nœud Proxmox, ou un cluster | 2 cœurs, 12 Go de RAM, 80 Go de disque | 8 cœurs, 32 Go, 200 Go |
| `doc` | hôte avec carte NVIDIA | 4 Go de mémoire vidéo | 24 Go et plus |
| `dev` | idem, avec ses propres cartes | 4 Go de mémoire vidéo | 32 Go et plus |

Il faut au moins doc ou dev :

- **doc seul** : chat, rédaction, documentation ;
- **dev seul** : agent de code, relecture, chat avec le modèle de code ;
- **les deux sur un même hôte** : la mémoire est partagée en deux, et chaque VM ne reçoit que ses cartes.

## Choisir les cartes

La mémoire de plusieurs cartes identiques s’additionne. Le palier conseillé est le plus grand qui tient dans ce total.

| Mémoire vidéo | Sur dev | Sur doc | RAM en plus |
| --- | --- | --- | --- |
| 4 Go | Qwen3.5 4B (32k) | Qwen3.5 4B (8k), images lues | aucune |
| 8 Go | Qwen3.5 9B (64k) | Qwen3.5 9B (64k) | aucune |
| 16 Go | Qwen3.8 27B IQ3 (48k) | Qwen3.8 27B IQ3 (32k), images lues | aucune |
| 24 Go | Qwen4 35B-A3B IQ4 (64k) | Qwen4 35B-A3B IQ4 (64k, 256k dès 28 Go), images lues | 12 Go |
| 32 Go | Qwen4 35B-A3B IQ4 (256k) | Qwen4 35B-A3B IQ4 (256k), images lues | 12 à 16 Go |
| 48 Go | Qwen4 35B-A3B Q6 (256k) | Qwen4 35B-A3B Q6 (256k), images lues | 22 Go |
| 64 Go | Qwen4 35B-A3B Q8 (256k) | Qwen4 35B-A3B Q8 (256k), images lues | 22 Go |
| 96 Go | Qwen3.8-Flash-Next Q4 (256k) ou Qwen4 35B-A3B Q8 | Qwen3.8-Flash-Next Q4 (256k), images lues | 30 Go |
| 128 Go | Qwen3.8-Flash-Next Q4 (512k) | Qwen3.8-Flash-Next Q4 (512k), images lues | 30 Go |

Le nombre entre parenthèses est le contexte : ce que le modèle lit et retient en une fois. 64k font une soixantaine de pages, 256k
environ 250. La « RAM en plus » est de la mémoire système, que Qwen4 et Qwen3.8-Flash-Next utilisent en complément de la carte ;
l’installation prévient s’il en manque.

> **Conseil.** Ajoute à doc une petite carte de 4 à 8 Go, dite « carte de recherche ». Les réponses sourcées gagnent en précision
> sans ralentir le modèle.

La complétion de code, les modèles candidats et le choix entre les deux modèles du palier 96 Go sont détaillés en annexe A.

## Préparer Proxmox

- Proxmox VE 9, avec la virtualisation et l’IOMMU actives (Intel VT-x et VT-d, ou AMD-V et AMD-Vi).
- Dans le BIOS, « Memory Mapped I/O above 4 GB » ou « Above 4G decoding » activé : indispensable aux cartes de plus de 8 Go.
- Un câble d’alimentation pour chaque carte de plus de 75 W, et des alimentations prévues pour la somme des cartes.
- Deux stockages : un pour les disques des VM, un pour les sauvegardes (type « VZDump backup file »), de préférence sur un autre disque.
- Un pont relié au réseau isolé, par exemple `vmbr1`, et trois adresses libres.

Hibou vérifie l’IOMMU et confie les cartes aux VM sans redémarrer l’hôte.

## Préparer la machine connectée

Elle sert à fabriquer le bundle. Il lui faut Ubuntu avec Docker, `python3-venv`, `git`, `zstd`, `openssl` et `rsync`, et un **disque
séparé** de 20 à 300 Go selon les modèles. Hibou refuse d’écrire le bundle sur le disque système.

Si l’hôte Proxmox a lui-même accès à Internet, tu n’as pas besoin de cette machine.

# 3. Préparer le bundle

*Pour l’administrateur.* Le bundle contient tout ce qu’il faut pour installer Hibou sans Internet. Tu réponds à quelques questions, puis il se prépare seul.

## Choisir ta méthode

| | Hôte Proxmox connecté | Réseau isolé |
| --- | --- | --- |
| Pour qui | tu as Internet sur l’hôte | les serveurs n’ont pas Internet |
| Où se prépare le bundle | dans une VM temporaire, sur l’hôte | sur la machine connectée |
| Transport | aucun | un disque |
| Installation | enchaînée d’office | chapitre 4 |

## Avec un hôte connecté

**Sur l’hôte Proxmox qui portera forge, en root :**

```bash
curl -fsSL https://marty-mcfiy.github.io/Hibou/installer.sh | bash
```

La commande télécharge la dernière version, vérifie son empreinte et ses signatures, puis pose les questions du menu. Au moindre écart,
elle s’arrête sans rien exécuter. Elle prépare le bundle dans une VM temporaire, l’arrête, et installe forge, doc et dev. Les VM de
Hibou, elles, restent sans Internet.

Depuis l’archive, la même chose se lance avec `sudo ./hibou en-ligne /var/lib/hibou/bundle`. Une fois terminé, passe à « Contrôler
l’installation », au chapitre 4.

## Avec un réseau isolé

1. Sur la page des versions publiées de Hibou, télécharge `hibou-<version>.tar.gz` et son empreinte `hibou-<version>.tar.gz.sha256`.
2. Vérifie et ouvre l’archive.

    ```bash
    sha256sum -c hibou-0.35.0.tar.gz.sha256
    tar xzf hibou-0.35.0.tar.gz && cd hibou-0.35.0
    ./hibou autotest
    ```

3. Branche le disque du bundle, puis réponds aux questions. L’annexe B les détaille une à une.

    ```bash
    ./hibou telecharger /mnt/hibou/bundle
    ```

4. Laisse travailler : les modèles se téléchargent avec reprise après coupure. Puis contrôle le résultat.

    ```bash
    ./hibou verifier /mnt/hibou/bundle
    du -sh /mnt/hibou/bundle
    ```

> **Attention.** La phrase de passe demandée au menu chiffre les secrets du bundle. Note-la hors ligne, à deux endroits : sans elle, le
> bundle ne sert plus à rien.

## Modifier un bundle existant

Relance `./hibou telecharger` sur le même dossier, toujours avec le même utilisateur. Le menu propose :

- **La garder** : ne retélécharge que ce qui a changé ;
- **Changer seulement les cartes et les modèles** ;
- **Changer les composants de forge** : un composant décoché s’arrête à la mise à jour suivante, ses données restent ; recoché, il revient ;
- **Changer le modèle des documents exportés**.

Applique ensuite le changement avec une mise à jour (chapitre 16).

# 4. Installer et contrôler

*Pour l’administrateur.* Trois commandes installent Hibou, deux autres prouvent que tout marche. Compte une heure environ.

## Installer forge, doc et dev

1. Démonte le disque du bundle et branche-le sur l’hôte de forge. En root :

    ```bash
    cd /mnt/hibou/bundle
    ./hibou verifier
    ./hibou installer forge
    ```

2. Sur l’hôte des cartes de doc :

    ```bash
    ./hibou installer doc
    ```

3. Sur l’hôte des cartes de dev :

    ```bash
    ./hibou installer dev
    ```

4. De retour sur l’hôte de forge, remplis la base « Hibou · Templates » du chat, qui a besoin de doc :

    ```bash
    ./hibou mettre-a-jour forge
    ```

5. Sur les autres nœuds d’un cluster, s’il y en a, installe la supervision de l’hôte :

    ```bash
    ./hibou installer noeud
    ```

| Étape | Durée mesurée, avec une carte de 8 Go par serveur |
| --- | --- |
| forge | 27 min |
| doc | 16 min 30 s |
| dev | 19 min |

> **Conseil.** Si une étape échoue, lis le message, corrige, puis relance la même commande : ce qui est déjà fait passe vite.

## Récupérer les accès

Les adresses et les clés des personnes sont écrites sur forge dans `/root/hibou-acces.txt`, lisible par root seulement. Remets à chacun la
sienne, puis efface le fichier. Tu retrouves les clés dans la page d’administration, onglet Personnes (chapitre 12).

## Rendre Hibou joignable

Les postes doivent trouver les noms de Hibou. Au choix :

- utilise forge comme serveur DNS ;
- ou ajoute l’adresse de forge dans le fichier `hosts` des postes, pour `<domaine>`, `accueil`, `forge`, `chat`, `code`, `docs`,
  `supervision`, `alertes`, `llm-doc` et `llm-dev`, selon les composants installés.

Chaque personne prépare ensuite son poste en suivant le chapitre 5.

## Contrôler l’installation

**Sur chaque hôte :**

```bash
./hibou diagnostic
```

Le diagnostic contrôle tout ce qui tourne : VM, cartes, pilote, services, certificats, sauvegarde, cluster. Le rapport va dans `/root` et
son bilan dans la supervision.

**Sur l’hôte de forge :**

```bash
./hibou essai
```

L’essai crée un compte temporaire et refait le parcours complet d’une personne :

- connexion au chat, à l’agent et à la supervision ;
- réponse sourcée, rédaction d’une procédure, fichiers joints (Word, Excel, PowerPoint, PDF, PDF scanné) ;
- export, publication d’un document, documentation d’un dépôt ;
- agent de code, tests et relecture d’une pull request, notification.

Il efface ensuite le compte. Ce qui touche un composant non installé est marqué « SAUTÉ ».

## Essayer une version sur un banc

Un banc est une installation qui ne sert qu’aux essais. Sur son hôte, `hibou banc` enchaîne seul la mise à jour, le diagnostic, l’essai
complet, les essais propres à chaque version, les captures d’écran, puis le retour arrière. Un échec n’arrête pas la suite : tous les
défauts arrivent dans un seul compte rendu, avec ce qui reste à essayer à la main.

```bash
./hibou banc declarer <domaine>     # une seule fois
./hibou banc                        # tout, depuis le dossier du nouveau bundle
./hibou banc versions,captures      # seulement ces étapes
```

Étapes possibles : `avant`, `maj`, `diagnostic`, `essai`, `versions`, `captures`, `retour`. Compte rendu, journaux et captures vont dans
`/var/lib/hibou/banc/<date>` ; `rapport.md` est nettoyé des noms et des adresses, relis-le quand même avant de l’envoyer.

**Jamais sur une installation utilisée** : le retour arrière efface tout ce qui a été fait depuis la mise à jour. La commande refuse de
tourner sur un hôte non déclaré, sur d’autres VM que celles déclarées, ou dès qu’un compte est apparu dans la forge depuis la déclaration.
Elle le vérifie au départ, puis juste avant la mise à jour et juste avant le retour arrière. Ne déclare jamais une installation où des personnes travaillent.

## Mesurer la qualité et la vitesse

Deux mesures complètent l’essai. Elles servent surtout après un changement de cartes ou de modèle.

| Commande | Répond à | Quand |
| --- | --- | --- |
| `hibou evaluer tout`, sur forge | les réponses sont-elles bonnes ? | seule, chaque dimanche à 4 h |
| `hibou bench`, sur l’hôte de forge | à quelle vitesse, avec quelle charge ? | après une mise à jour ou un changement de cartes |

L’évaluation note les modèles sur du code, de la rédaction et de la vision. La mesure de vitesse charge les cartes 10 à 40 minutes ; en
heures ouvrées, de 8 h à 19 h du lundi au vendredi, elle demande de confirmer (`--oui`). Son rapport est un ticket « Banc d’essai » du dépôt
`hibou-bench`, comparé au précédent ; l’annexe A dit ce qu’il mesure.

# Partie B — Utiliser au quotidien

Poser une question, écrire un document, développer. Rien à installer sur un serveur, aucune commande d’administration.

# 5. Préparer ton poste

*Pour toute l’équipe.* Cinq minutes la première fois : un certificat à installer, un mot de passe à changer, et une seule connexion pour tout.

## Te connecter la première fois

1. Ouvre `http://<domaine>`, en HTTP pour cette première visite.
2. Télécharge le certificat de Hibou et installe-le dans ton système ou ton navigateur. La page donne la marche à suivre.
3. Ouvre `https://forge.<domaine>`, connecte-toi avec le mot de passe reçu et change-le.
4. Reviens sur `https://<domaine>` et choisis **Se connecter**. Le même compte ouvre ensuite le chat, l’agent et la supervision.

Si ton entreprise a relié Hibou à son annuaire, utilise directement ton compte habituel : il n’y a pas de mot de passe à changer.

![L’accueil : ton espace de travail, « Pour toi », les services et l’installation du poste](../captures/charte-3/accueil-brume.png)

## Lire la page d’accueil

Une fois connecté, **Pour toi** montre tes tickets ouverts, les pull requests qui attendent ta relecture et tes derniers documents publiés.
Ces listes sont lues dans la forge avec tes propres droits, au moment où tu ouvres la page. Rien n’est stocké.

**Nouveau dans Hibou** présente deux ou trois changements de la version installée. **Essayer** ouvre le chat avec un exemple de demande déjà écrit : relis-le, change-le, puis envoie.

**Ouvrir mon espace** réunit le chat et l’agent de code dans une page, sur deux onglets ; **Aller au code** ouvre directement le second. Tout marche aussi sur un téléphone.

## Installer les outils sur ton poste

Facultatif : seulement si tu veux OpenCode dans ton terminal, ou Hibou dans ton éditeur.

1. Dans le cadre « Installer sur ton poste » de l’accueil, choisis Windows ou Linux et copie la commande.

    ```text
    Windows, dans PowerShell :
    irm http://accueil.<domaine>/postes/installer.ps1 | iex

    Linux :
    (curl -fsSL http://accueil.<domaine>/postes/installer.sh || wget -qO- http://accueil.<domaine>/postes/installer.sh) | bash
    ```

2. Donne ton identifiant et ton mot de passe de la forge. Ils ne sont ni affichés ni gardés.
3. Sous Windows, compare l’empreinte du certificat affichée par la fenêtre avec celle de la page d’accueil. Réponds « Non » si elles diffèrent.
4. Choisis OpenCode, l’éditeur, ou les deux.

Pour mettre ton poste à jour, relance la même commande : elle ne redemande plus tes identifiants, même si OpenCode est ouvert. Elle garde
sur le poste un accès en lecture seule à la forge, lisible par toi seul.

> **À savoir.** Git n’est pas fourni sous Windows : installe-le à part si tu en as besoin. Sur un Linux sans `curl` ni `wget`, prends le ZIP de
> ton dépôt `poste-opencode` et lance `INSTALLER-OPENCODE` ou `INSTALLER-EDITEUR`.

## Donner un avis ou une idée

« Donner un avis » et « Proposer une idée », sur l’accueil ou en haut de l’espace de travail, ouvrent un court formulaire.

- Ton nom et ton texte sont visibles de toute l’équipe. Rien d’autre n’est joint, ni conversation ni fichier.
- Le sujet existe déjà ? Ouvre-le et ajoute un pouce levé : plus il y en a, plus il remonte.
- La réponse arrive sous ton ticket, que « Pour toi » te montre tant qu’il est ouvert.

# 6. Poser une question

*Pour toute l’équipe.* Écris ta question comme à un collègue. Hibou cherche dans la documentation de ton entreprise et te dit d’où vient sa réponse.

## Poser ta question

1. Ouvre `https://chat.<domaine>`.
2. Garde le modèle **Hibou**, choisi d’office : c’est presque toujours le bon.
3. Écris ta question avec les mots que tu emploies au travail, puis envoie.

![Une réponse de Hibou, avec sa commande et le lien vers la procédure qui l’explique](../captures/charte-3/chat-brume.png)

| Modèle | Quand le choisir |
| --- | --- |
| **Hibou** | questions, documents, fichiers joints, publication |
| **Hibou · Code** | une question de code, sans passer par l’agent du chapitre 9 |

## Vérifier d’où vient la réponse

Hibou cherche dans les pages relues de la documentation et, si elle est installée, dans la base de sécurité : ANSSI, CERT-FR, CNIL, NIST,
OWASP, textes européens et les textes de référence de ton entreprise.

La ligne **« Sources : »**, à la fin de la réponse, mène à la section exacte de chaque page utilisée. Si la documentation ne couvre pas ta
question, Hibou le dit et propose d’écrire la page manquante.

> **Conseil.** Note les réponses avec le pouce levé ou baissé. Une page citée dans des réponses mal notées est signalée à son responsable.

Hibou annonce parfois « Je cherche dans la base… » sans aller plus loin. Il relance alors la recherche seul ; s’il s’arrête quand même, écris
« vas-y ».

## Chercher dans le code et les tickets

Demande dans quel dépôt se trouve une fonction, quel projet fait quoi, ou s’il existe déjà un ticket sur un problème :

- « Dans quel dépôt est le test de la fonction slug ? »
- « Y a-t-il un ticket sur les accents mal retirés ? »

Hibou cherche dans la branche principale de tous les dépôts et dans les tickets, puis répond avec un lien vers le fichier, à la bonne ligne.

## Faire un ticket de la conversation

1. Écris **« Fais-en un ticket dans outils »**, avec le nom exact du dépôt, ou tape `/ticket`.
2. Relis le ticket que Hibou a écrit et demande tes corrections.
3. Clique sur le lien sous le ticket : le formulaire de la forge s’ouvre, déjà rempli. Crée le ticket.

Tant que tu n’as pas validé ce formulaire, rien n’est envoyé.

## Joindre un fichier

Joins jusqu’à 200 Mo : Word, Excel, PowerPoint, PDF, archive `.zip`, schéma draw.io ou n’importe quel fichier texte (journal, configuration,
script). Les PDF scannés passent par la reconnaissance de caractères.

Hibou lit tout le document tant qu’il tient dans sa mémoire de travail : une cinquantaine de pages sur un serveur courant, moins sur une petite carte.
Un document plus long est lu par extraits, du début à la fin, et Hibou te dit quelle part il a lue. Pour un détail précis, joins alors seulement la
partie utile.

| Si… | Alors |
| --- | --- |
| c’est un ancien `.doc` ou `.ppt` | enregistre-le d’abord en `.docx` ou `.pptx` |
| c’est un programme ou une base de données | Hibou ne peut pas le lire ; il le dit et propose une autre forme |
| c’est une image | elle est lue si le modèle de doc voit les images : tous les paliers sauf 8 Go |
| un tableur contient des références comme « 12E345 » | mets-les entre guillemets, sinon elles sont lues comme des nombres |
| c’est un tableau trop long pour être lu | pose ta question quand même : Hibou calcule sur toutes les lignes (ci-dessous) |
| le document est très long | il doit tenir dans le contexte du modèle : une soixantaine de pages en 64k, environ 250 en 256k |

## Calculer sur un tableau

1. Joins le fichier : `.xlsx`, `.xlsm`, `.csv` ou `.tsv`.
2. Pose ta question : « Quel site a coûté le plus cher ? Trace le coût par mois. »

Hibou écrit un petit programme, qui lit toutes les lignes et fait le calcul dans ton navigateur. Le premier calcul d’une page prend quelques secondes de
plus. Garde l’onglet ouvert jusqu’à la réponse. Pour voir le calcul, ouvre le bloc replié au-dessus de la réponse.

## Dicter ta question

1. Clique sur le micro de la barre de saisie, et autorise le micro la première fois.
2. Parle, puis valide : le texte s’écrit dans la barre.
3. Relis-le, surtout les noms de machines, puis envoie.

Ta voix est transcrite par le serveur de Hibou. Elle ne sort pas de l’entreprise.

## Garder tes propres documents sous la main

1. Ouvre **Espace de travail**, puis **Connaissances**, et choisis **Créer**.
2. Dépose tes fichiers dans cette base. Tu es seul à la voir.
3. Dans le chat, tape `#` et son nom : Hibou répond à partir de ces fichiers.

## Ranger et partager tes conversations

Trois dossiers t’attendent dans la barre latérale : **Procédures**, **Dépannage** et **Comptes rendus**. Chacun a une consigne, que Hibou suit dans
les conversations que tu y ranges. Renomme-les, réécris la consigne ou supprime-les : ils ne reviennent pas.

Un dossier se partage avec une de tes équipes, jamais plus largement.

> **Attention.** Tout ce que contient un dossier partagé devient lisible par l’équipe, y compris ce que tu y ajoutes ensuite et ce qu’une
> réponse disait déjà. Relis avant de partager.

- Les documents joints au dossier restent soumis aux droits de chacun.
- Tes souvenirs restent à toi. Dans un dossier partagé, le chat n’utilise ni tes souvenirs ni tes autres conversations.
- Si tu quittes l’équipe, le partage avec elle s’arrête.

## Faire retenir une information

Hibou ne retient rien de lui-même. C’est toi qui décides :

- commence ton message par **« Souviens-toi que … »** pour qu’il garde l’information d’une conversation à l’autre ;
- écris **« Oublie que … »** avec quelques mots du souvenir pour l’effacer.

Il se sert ensuite des seuls souvenirs qui concernent ta question. Pour les voir, les effacer ou couper la fonction : **Réglages**,
**Personnalisation**, **Mémoire**. Les souvenirs ne servent ni dans une conversation partagée, ni dans une demande programmée.

## Faire une recherche approfondie

Une question large demande plusieurs recherches. Clique sur la loupe **Recherche approfondie** sous une réponse : Hibou reprend ta question,
cherche dans la documentation, le matériel, le code et les tickets, puis ajoute un rapport sous la réponse, avec ses sources.

Il ne cite que ce que tu as le droit de lire, et dit ce qui n’a pas répondu. Clique de nouveau pour refaire le rapport ; les boutons d’export le
prennent avec la réponse.

## Attendre ton tour, garder une longue conversation

Une carte traite une demande à la fois. Si d’autres passent avant toi, le chat te l’annonce, et le message disparaît quand ta réponse commence.
Il te prévient aussi si le serveur est arrêté.

Une longue conversation n’est jamais coupée. Quand elle remplit 70 % de ce que le modèle peut lire, les anciens échanges sont résumés et les
quatre derniers messages restent tels quels. Pour l’empêcher :

- dans une conversation, avec le bouton « Compression du contexte » de la barre de saisie ;
- partout, avec ton réglage « Ne jamais compresser mes conversations ».

# 7. Rédiger un document

*Pour toute l’équipe.* Dis à Hibou ce que tu veux écrire : il choisit le gabarit, rédige, puis tu exportes ou tu publies.

## Demander un document

1. Commence par ce que tu veux : « Rédige une procédure pour… », « Écris une fiche technique sur… ».
2. Donne les faits que tu connais. Ce qui manque est marqué « À compléter : », jamais inventé.
3. Relis, puis demande tes corrections dans la même conversation.

Hibou reconnaît cinq types : procédure ou mode opératoire, fiche technique, guide utilisateur, document d’architecture, note de décision. Il joint
le gabarit de ton entreprise et l’indique dans le chat.

> **Conseil.** Tu as ton propre modèle de compte rendu ou de fiche ? Colle-le dans ta demande avec les faits. Hibou garde tes titres dans l’ordre
> et remplit tes tableaux.

## Gagner du temps avec les commandes rapides

Tape `/` dans le champ de saisie. Chaque commande ouvre un petit formulaire.

| Pour | Commandes |
| --- | --- |
| rédiger | `/procedure`, `/fiche-technique`, `/guide`, `/architecture`, `/decision`, `/compte-rendu` |
| illustrer | `/schema` |
| transmettre | `/presentation`, `/fiche-revision`, `/quiz`, `/resume-audio` |
| traiter un fichier joint | `/remplir`, `/anonymiser` |
| garder ce qui vient d’être réglé | `/ticket` (chapitre 6), `/en-procedure` : une procédure à relire, puis à publier |
| reprendre un texte | `/resume`, `/corriger`, `/traduire` |
| suivre une procédure de l’équipe | `/` puis quelques lettres de son titre (chapitre 8) |

## Relire, traduire, exporter

Les boutons sous chaque réponse :

| Bouton | Ce que tu obtiens |
| --- | --- |
| **Relire** | un avis replié sous la réponse : prêt à publier, quelques points à revoir, ou à corriger. Il contrôle les sections, l’en-tête et les « À compléter » |
| **Traduire** | la version anglaise, ou française si le texte est en anglais. Commandes, code et adresses ne changent pas |
| **PDF** | le document mis en page |
| **Word** | un `.docx` modifiable |
| **PowerPoint** | une diapositive par titre |
| **Excel** | un onglet par tableau, sinon une ligne par paragraphe |
| **Publier** | une demande de publication dans la documentation (chapitre 8) |

L’avis de **Relire** est consultatif et n’est jamais publié.

## Remplir un modèle Word ou Excel

1. Joins le modèle vide (formulaire, fiche, bon) et, si besoin, le document qui contient les informations.
2. Écris **« Remplis ce modèle »** avec tes informations, ou tape `/remplir`.
3. Ouvre le fichier joint à la réponse. Sous la réponse, un tableau dit ce qui a été inscrit et ce qui manque.

Hibou remplit les pointillés, les `{{champs}}`, les cases à cocher et les cellules vides à côté d’un intitulé. La mise en page ne bouge pas, les formules
d’Excel non plus. Une information absente reste à compléter : elle n’est pas inventée.

## Anonymiser avant un envoi à l’extérieur

1. Joins le document, ou colle le texte, et écris **« Anonymise ce document »** (ou `/anonymiser`).
2. Hibou remplace les noms, courriels, téléphones, adresses, numéros et mots de passe par des repères : `[Personne 1]`, `[Adresse IP 2]`.
3. **Relis le fichier avant de l’envoyer.** Un nom est resté ? Écris « Anonymise aussi Dupont, Projet Lynx ».
4. Quand tu reçois une réponse, colle-la après **« Remets les vrais noms : »**, dans la même conversation.

> **Attention.** La table de correspondance reste dans ta conversation. Ne l’envoie pas avec le document. Les images ne sont pas traitées.

## Préparer une présentation, une fiche, un quiz ou un résumé audio

Joins tes documents, ou cite une page de la documentation, puis demande :

| Demande | Résultat |
| --- | --- |
| « Fais une présentation » ou `/presentation` | un PowerPoint à ton modèle, joint à la réponse ; ce qu’il faut dire est dans les notes |
| « Fais une fiche de révision » ou `/fiche-revision` | une page : l’essentiel, les valeurs, les étapes, les pièges |
| « Fais un quiz » ou `/quiz` | des questions à cocher, à côté de la conversation ; **Corriger** donne ton score et les explications |
| « Fais un résumé audio » ou `/resume-audio` | deux minutes à écouter dans la réponse, et le fichier à garder ; le texte lu est dessous |

Le quiz est pour toi : ton score n’est gardé nulle part.

## Utiliser la charte de ton entreprise

Word et PowerPoint suivent le modèle choisi à l’installation : Hibou, Classique, Moderne, Sobre ou celui de ton entreprise. Le titre, la version,
l’auteur, la date et le valideur viennent de l’en-tête du document. Le PDF garde la charte de Hibou.

Pour une autre charte :

1. joins-la à la conversation : guide en PDF, Word ou PowerPoint, logo, polices ;
2. exporte : les couleurs, les polices et le logo sont repris ;
3. choisis **Garder la charte** pour la proposer à toute l’équipe, dans le dépôt `hibou-chartes`. Avec `defaut: true`, elle s’applique à tous les
   exports.

## Dessiner un schéma

Décris les éléments et leurs liens, avec les noms exacts que tu veux lire. Le chat dessine aussitôt et propose un bouton pour télécharger.

![Un schéma dessiné dans le chat à partir d’une description](../captures/0.23.0/chat-schema.png)

Tu as déjà un schéma draw.io ? Joins-le : Hibou le relit page par page, le redessine et rédige le document d’architecture qui va avec.

## Retrouver ce que Hibou a créé

Demande une page web, une maquette, un schéma ou un tableau. Le bouton **Créations**, en haut à droite, ouvre un panneau qui rassemble tout ce que
la conversation a produit, un onglet par création. Une page ou une image s’y ouvre seule dès qu’elle est écrite.

| Création | Ce que tu peux en faire |
| --- | --- |
| **Page** | l’essayer sur place, l’ouvrir en plein écran, la télécharger en HTML |
| **Schéma**, **Image** | la télécharger en PNG ou en SVG, l’ouvrir en plein écran |
| **Tableau** | le télécharger pour un tableur (CSV), ou le copier puis le coller dans Excel |

Pour changer une création, demande-le dans la conversation : la nouvelle version arrive dans un nouvel onglet, l’ancienne reste. Une page
tourne isolée : elle ne voit ni tes conversations ni ton compte, et ne charge rien d’extérieur. Une conversation temporaire n’a pas de Créations.

## Créer une image ou une icône

Si l’administrateur a installé la création d’images :

- le bouton **Image**, sous le champ de saisie, crée une illustration depuis une description en français ;
- l’outil **Créer une icône** rend un dessin détouré, aux couleurs de la charte, à télécharger en SVG.

Une image ne sait pas contenir de texte lisible : pour cela, demande un schéma. Avec une carte de 4 Go, compte une douzaine de secondes par image, et
préfère des pictogrammes simples.

## Programmer une demande

Le chat peut poser une demande à heure fixe. Clique sur ton nom, puis **Automatisations**, et donne la demande, le modèle « Hibou » et l’horaire.
La réponse arrive dans une conversation. Pour la recevoir aussi ailleurs, termine le **nom** de l’automatisation ainsi :

| Nom | La réponse arrive aussi |
| --- | --- |
| `Bilan du lundi [notification]` | en notification, aux administrateurs |
| `Bilan du lundi [ticket hibou/suivi]` | en ticket dans ce dépôt, au nom de `hibou-redac` |

Une tâche travaille avec les droits de la personne qui l’a créée. Avec l’un de ces noms, un échec est signalé par une notification.

> **À savoir.** Au départ, seul l’administrateur du chat peut programmer des demandes. Il ouvre cette fonction à un groupe dans Administration,
> Utilisateurs, Groupes, case « Automatisations ». Ces personnes pourront alors notifier les administrateurs et écrire un ticket dans tous les dépôts de l’équipe Hibou.

# 8. Publier la documentation

*Pour toute l’équipe.* Un document suit toujours le même chemin : brouillon, relecture, publication. Une personne a le dernier mot.

## Publier un document

1. Dans le chat, choisis **Publier** sous le document, ou demande-le à Hibou. Une pull request s’ouvre à ton nom dans `hibou-docs`. Si la page
   existe déjà, c’est une nouvelle version qui est proposée.
2. Le contrôle automatique vérifie le style, les sections du gabarit et les schémas.
3. Le relecteur de Hibou commente ligne par ligne, avec la gravité de chaque point.
4. Une autre personne corrige si besoin, approuve et fusionne.
5. La page paraît sur `docs.<domaine>`, et le chat s’en sert aussitôt comme source.

![Une pull request dans la forge : la discussion, l’avis du relecteur, la fusion](../captures/charte-3/forge-brume.png)

> **À savoir.** L’avis du relecteur est consultatif. Il revérifie chaque remarque sur le fichier entier avant de la publier. Avec un petit modèle, certains points se discutent : la décision reste humaine.

## Documenter un dépôt de code

Demande dans le chat : « Documente le dépôt `modele-projet` ». En une minute environ, Hibou lit le code, rédige la fiche technique et le document
d’architecture, et ouvre une seule pull request pour les deux.

Relis avant de fusionner. Hibou décrit ce qu’il a lu, 40 000 caractères au plus, et marque « À compléter » ce que le code ne dit pas.

Ces pages se tiennent à jour : chaque nuit, si le code a changé, Hibou propose une nouvelle version, pour trois dépôts au plus. Le responsable et la
date de revue que tu as mis sont gardés.

## Garder les pages à jour

Deux lignes facultatives dans l’en-tête d’une page :

```yaml
responsable: emma        # compte chargé de la page
revue: 2027-06-30        # date de la prochaine relecture
```

Un ticket unique, **« Pages à revoir »**, liste les pages :

- dont la date de revue est passée, ou qui n’ont pas bougé depuis douze mois ;
- dont le code a changé, ou dont le dépôt a été supprimé ;
- citées dans des réponses mal notées.

Les responsables y sont assignés, et il se ferme seul quand la liste est vide. Pour un autre délai que douze mois, pose un fichier `.revue-mois`, qui
contient un nombre de mois, dans un dossier de `docs/`, ou la ligne `revue-mois: 6` dans une page.

## Réserver une page à une équipe

Chaque équipe a son dépôt, `hibou-equipes/<équipe>`. Elle seule et les administrateurs le lisent. Une page s’y écrit comme dans `hibou-docs`, dans `docs/`,
et passe par la même relecture. Une fois fusionnée, elle est sur le site et dans le chat, pour l’équipe seulement.

- **Ouvrir le dépôt d’une équipe** : crée l’équipe dans l’organisation `hibou` de Forgejo et ajoutes-y ses membres. Son dépôt est prêt une minute après, et suit
  les arrivées et les départs. Pour les équipes `doc`, `dev` ou `administration`, crée toi-même un dépôt de ce nom dans `hibou-equipes`.
- **Faire lire la page à une autre équipe** : ajoute `equipes: direction` à son en-tête, ou pose un fichier `.equipe`, un nom par ligne, dans le dossier. Cette équipe la
  lit sur le site et dans le chat, sans accès au dépôt.
- **Deux pages à la même adresse** : celle de `hibou-docs` l’emporte. Donne un autre nom à la tienne.

`hibou-docs` refuse une page qui porte `equipe:` : range-la dans le dépôt de l’équipe. Depuis le chat, **Publier** te donne le lien pour la créer au bon endroit.

> **Après la mise à jour en 0.35.0.** Si `hibou-docs` contenait des pages réservées, elles sont déjà dans le dépôt de leur équipe, avec leur historique et aux mêmes
> adresses sur le site. Supprime ta copie de `hibou-docs` et clone-le de nouveau : l’ancienne n’est plus acceptée. L’ancien dépôt entier, tickets et pull requests compris,
> reste chez les administrateurs, dans l’organisation `hibou-administration`.

## Lancer une procédure d’un mot

Une procédure relue peut se lancer depuis le chat et depuis l’agent :

1. ajoute `reutilisable: oui` à l’en-tête d’une page au gabarit « procédure » et, si tu veux, `description:` avec la phrase à afficher dans la liste ;
2. fais-la relire et fusionner, comme d’habitude.

- **Dans le chat**, tape `/` puis quelques lettres du titre, choisis-la dans la liste, ajoute ta demande (« fais-le pour srv-1 ») et envoie. Le nom
  écrit en entier sans le choisir ne joint rien.
- **Dans l’agent**, tape `/procedure-<nom de la page>`. Il peut aussi la choisir seul. La page web la connaît en 5 minutes environ ; un poste, au
  lancement suivant de `hibou`.

Hibou suit les étapes dans l’ordre et demande ton accord avant de supprimer, d’arrêter ou de remplacer quelque chose. Dans le chat, il te guide et
n’exécute rien. Une page réservée à une équipe n’est proposée qu’à ses membres, dans le chat seulement. Pour retirer la procédure, retire la ligne de
l’en-tête.

## Modifier un gabarit

Les gabarits sont dans `hibou-docs`, un fichier `templates/<type>.md` chacun. Propose ton changement par pull request : dès la fusion, il sert dans le chat, dans
**Relire** et dans le contrôle automatique.

## Reprendre d’anciens documents

Dépose-les dans le dépôt **`hibou-import`** : Word, PowerPoint, PDF, draw.io, Markdown ou texte. Toutes les 5 minutes, Hibou en prend trois, les réécrit
fidèlement sur le bon gabarit et ouvre une pull request pour chacun.

L’original passe ensuite dans `traites/`, avec le lien, ou dans `en-echec/`, avec la raison.

> **Attention.** Un PDF scanné est lu par reconnaissance de caractères, 60 pages au plus. Relis surtout les chiffres, les adresses et les numéros de série.

## Ranger la documentation du matériel

Glisse manuels, fiches et photos de plaques signalétiques dans le dossier `a-ranger/` du dépôt **`materiel`**. En 5 minutes, Hibou reconnaît le constructeur, le modèle et la
version, puis range chaque document sous `<constructeur>/<modèle>/`. Le chat répond ensuite sur ces documents.

- Un doublon est écarté.
- Un doute ? Le document va dans `a-verifier/`, avec une question à côté.

Hibou arrive déjà avec les fiches de 4 716 équipements de 35 grandes marques. Cite le modèle dans ta question : « Combien de ports PoE sur le C9300-48P ? ». Elles donnent les
ports, l’alimentation, les dimensions et le lien du constructeur. Tu les parcours dans le dossier `fiches-livrees/` du même dépôt.

> **À savoir.** Ces fiches ne donnent ni débit, ni performances, ni prix. Pour ton propre matériel, dépose aussi le PDF du constructeur dans `a-ranger/`.

## Répondre aux questions qui reviennent

Chaque lundi, le ticket **« Questions fréquentes »** de `hibou-docs` montre les sujets demandés par au moins trois personnes en 30 jours : ceux qui n’ont aucune page, ceux
restés sans réponse, et la page la plus proche. « Rédiger avec Hibou » lance l’écriture.

Le ticket ne contient ni la question telle quelle, ni nom, ni date.

## Lire la documentation hors ligne

Si l’administrateur a installé le composant **partage**, la documentation est copiée à chaque publication dans `\\forge.<domaine>\documentation`, en lecture seule. Ouvre
`site/index.html` : la recherche marche aussi, même quand forge est arrêtée. Le dossier `markdown` contient les sources.

# 9. Développer avec l’agent

*Pour l’équipe dev.* Décris ce que tu veux. L’agent crée une branche, écrit le code, lance les tests et ouvre la pull request. Tu relis, tu fusionnes.

## Commencer une session

1. Ouvre `https://code.<domaine>`, ou l’onglet **Code** de l’espace de travail. C’est ton instance, personne d’autre ne s’en sert.
2. Une session neuve t’attend. Sous le champ, choisis ton projet : au départ, c’est le dossier `workspace`.
3. Décris le résultat attendu, et comment on saura qu’il est bon.

![Une session de l’agent : la demande, le code proposé, la suite](../captures/charte-3/code-brume.png)

L’agent crée le dépôt s’il n’existe pas, travaille sur une branche `agent/<numéro>-<sujet>`, installe ce qu’il faut depuis le miroir, lance les tests, puis ouvre la
pull request « Demandé par @toi ». Le relecteur la commente, et une personne la fusionne.

## Choisir ce que l’agent fait seul

Au départ, l’agent te demande ton accord avant toute commande inhabituelle. Trois modes : **Build**, le mode de départ ; **Plan**, qui lit sans rien modifier ; **Auto**, qui ne demande plus rien. Change-en par le menu sous le champ dans la page web, par `Maj + Tab` dans le terminal.

Dans tous les modes, il ne peut pas :

- pousser directement sur `main` ;
- utiliser `sudo` ou `apt` ;
- lire les secrets, ni en pousser un : `gitleaks` bloque l’envoi ;
- supprimer `.git`.

## Reprendre ce qui existe déjà

Avant d’écrire, l’agent cherche dans le code, la documentation et les tickets de tous les projets. Demande-le-lui avec tes mots : « Est-ce qu’un autre projet sait déjà lire
ces fichiers ? ». Il cite dans la pull request ce qu’il a repris.

## Voir la page web qu’il a faite

Quand l’agent crée ou modifie une page web, il l’ouvre au format bureau et au format téléphone, corrige ce qui déborde ou s’affiche en erreur, puis joint les deux images à la
pull request. Tu vois le résultat sans lancer le projet.

## Créer un projet

```bash
forgejo-nouveau-depot <projet> <langage>
```

Le dépôt naît avec un test qui passe et ses contrôles automatiques. Langages : `python`, `node`, `go`, `java` (Maven), `java-gradle`, `rust` et `dotnet`. Les
dépendances viennent du miroir. Gradle s’utilise sans wrapper, avec la commande `gradle`.

## Travailler depuis ton terminal

Installe d’abord OpenCode sur ton poste (chapitre 5). Dans le dossier de ton projet :

```bash
hibou
```

Tu retrouves le même agent et le même thème. Les menus restent en anglais. `hibou-code`, l’ancien nom, marche toujours.

> **À savoir.** Sur un hôte Proxmox, `hibou` reste le script d’administration : l’installateur du poste n’y touche pas, et Hibou · Code s’y lance avec `hibou-code`.

## Travailler depuis ton éditeur

L’installateur du poste branche Hibou sur VS Code et sur les IDE JetBrains présents. Si VS Code est absent, il installe **VSCodium**, sa version libre, avec les thèmes Hibou.
L’extension **Continue** apporte :

- le chat avec Hibou · Code ;
- des modifications à accepter ou à refuser ;
- la complétion pendant que tu écris, le plus souvent en moins d’une seconde.

Au premier lancement, ferme la carte qui propose des clés de services externes : Hibou n’en a pas besoin.

> **À savoir.** Pour brancher un autre éditeur sur la complétion, utilise l’adresse `https://llm-dev.<domaine>` et ta clé personnelle.

## Piloter ton poste à distance

Tu quittes ton bureau, le travail continue sur ton poste :

1. Dans OpenCode lancé par `hibou`, tape `/remote`.
2. Ouvre `https://code.<domaine>/hibou-poste/` sur ton téléphone ou un autre ordinateur, puis choisis **Ouvrir**.
3. Reprends la même conversation. Les commandes tournent sur ton poste, et les demandes d’accord s’affichent des deux côtés.
4. Pour couper, tape `/remote` de nouveau ou ferme le terminal.

| Pour | Fais |
| --- | --- |
| l’ouvrir à chaque lancement | `hibou-remote par-defaut oui` |
| continuer poste éteint | `/remote copier`, avant de l’éteindre : la conversation passe dans ton espace du serveur, sur le même dépôt s’il y est cloné |

Toi seul vois et ouvres tes postes, et chaque ouverture est journalisée. Le poste ouvre une seule connexion sortante, en SSH vers le port 22 de forge ; elle se rétablit seule
après une coupure. Il faut un client SSH, présent dans Windows 10, Windows 11 et Linux. Si ton compte est retiré ou ta clé remplacée, l’accès à tes postes se coupe.

# 10. Suivre un projet de code

*Pour l’équipe dev.* Chaque pull request est testée, analysée et relue avant qu’une personne ne décide. Tu peux aussi confier un ticket à l’agent sans ouvrir OpenCode.

## Confier un ticket à l’agent

1. Écris le ticket : ce qui est attendu, et comment le vérifier.
2. Pose l’étiquette **`hibou`**. L’agent le prend dans les 2 minutes.
3. S’il pose une question dans le ticket, réponds, puis remets l’étiquette `hibou`.
4. Relis la pull request. L’agent l’a corrigée jusqu’à ce que les tests passent.
5. Envoie tes remarques avec **Terminer la révision**. L’agent corrige sur la même branche et répond dans chaque fil.

Pour voir son plan avant le code, pose d’abord **`hibou-plan`** : l’agent l’écrit dans le ticket sans rien modifier. Corrige-le en commentaire, puis pose `hibou`.

Le ticket est gros ? Pose **`hibou-decoupe`** : l’agent propose de petits tickets. Corrige-les ou ferme ceux dont tu ne veux pas, puis pose `hibou` sur le gros ticket. Chaque étape
attend que tu aies fusionné la précédente.

Tu hésites sur la façon de faire ? Pose **`hibou-solutions`** : l’agent écrit trois solutions, les tests les départagent, et seule la meilleure t’est proposée. C’est environ trois
fois plus long.

Le ticket décrit un bug ? L’agent écrit d’abord un test qui le montre. La pull request dit si le défaut a bien été reproduit.

Pour une pull request ouverte depuis OpenCode, pose `hibou` sur la pull request : l’agent reprend toutes les remarques ouvertes, celles du relecteur comprises.

> **À savoir.** Quand une remarque vaut pour tout le dépôt, l’agent propose de la retenir dans `AGENTS.md`. C’est une pull request comme les autres : relis-la, corrige la règle si
> besoin, puis fusionne.

| Étiquette | Où en est le ticket |
| --- | --- |
| `hibou-en-cours` | l’agent travaille |
| `hibou-questions` | il attend ta réponse |
| `hibou-plan-pret` | son plan attend ton avis |
| `hibou-suite` | il fait les petits tickets dans l’ordre ; retire l’étiquette pour l’arrêter |
| `hibou-fait` | la pull request est ouverte, le lien est en commentaire |
| `hibou-echec` | il n’a pas réussi, la raison est en commentaire |

Seule l’équipe `dev`, ou un administrateur, peut confier un ticket. Posée par quelqu’un d’autre, l’étiquette est retirée.

## Ce que l’agent propose la nuit

À partir de 22 h 30, l’agent travaille seul sur les projets de l’organisation, sans jamais rien fusionner :

- il corrige les failles graves trouvées par l’analyse, quand la correction est à sa portée ;
- il écrit les tests d’un fichier souvent modifié qu’aucun test ne cite ;
- il accélère la page la plus lente, si elle dépasse une seconde ;
- il range un bloc répété, une fonction trop longue ou jamais appelée.

La part du code à ranger donne à chaque projet une note, de A à E, dans le tableau « Agent de code » de la supervision.

Chaque proposition est un ticket avec sa pull request, à relire comme les autres. Il y en a au plus une de chaque sorte par projet et par semaine. Une proposition ne te
convient pas ? Ferme le ticket : elle ne reviendra pas. Un mot de passe oublié dans le code n’est pas traité ici : une personne doit le changer.

Pour s’en passer, un administrateur ajoute `HIBOU_AGENT_NUIT=0` au fichier `config.env`, puis relance la mise à jour de forge.

## Essayer une pull request avant de la fusionner

Quand le projet est une application, Hibou la lance et donne son adresse dans la pull request : `https://<projet>-<numéro>.apercu.<domaine>`. Elle suit chaque envoi et disparaît
à la fermeture. Seule l’équipe `dev` peut l’ouvrir.

Hibou trouve seul comment la lancer. S’il se trompe, écris la commande dans le fichier `.hibou/demarrer` ; l’application doit écouter sur le port `$PORT`. Pour une vraie base de
données, écris `postgres` ou `mariadb` dans `.hibou/base` : l’application et les tests la trouvent dans `DATABASE_URL`.

Un aperçu n’a pas Internet et repart de zéro à chaque envoi : n’y mets rien à garder. Trois tournent à la fois ; un administrateur change ce nombre avec `HIBOU_APERCUS`.

## Revenir en arrière

Si une fusion casse les tests de `main`, Hibou ouvre la pull request qui l’annule et dit pourquoi. Fusionne-la, ou ferme-la si tu préfères corriger.

## Publier une version

Pose une étiquette de version sur le dépôt, comme `v1.2.0`. Hibou rédige la page de version d’après les pull requests fusionnées. Corrige-la si besoin : il ne la réécrit pas.

## Lire les contrôles d’une pull request

| Contrôle | Ce qu’il vérifie |
| --- | --- |
| Tests | `make test` s’il existe, sinon pytest (dossier `tests/`, fichiers `test_*.py` ou `*_test.py`), `npm test`, `go test`, `mvn test` ou `dotnet test` |
| `securite` | secrets oubliés (`gitleaks`), dépendances vulnérables (`osv-scanner`, Trivy), mauvaises configurations (Trivy), code à risque (Semgrep) |
| Relecteur | niveau de risque, résultat des tests et cause probable d’un échec, résumé, puis remarques sur les lignes concernées : bloquant, important ou mineur |

Tout tourne sans Internet, avec les bases de failles apportées par le bundle. Un nouveau push pendant la relecture est relu juste après.

## Lire la fiche technique d’un dépôt

À chaque fusion sur `main`, la page « Fiche technique » du wiki est réécrite : langages, dépendances, commandes de test, arborescence et résultats des analyses.

## Mettre à jour les dépendances

Chaque lundi, Hibou compare les fichiers `requirements*.txt` et `package.json` au miroir. S’il existe une version stable plus récente d’un paquet figé, il ouvre la pull request « Mise à jour des
dépendances », avec un tableau avant et après. Il n’y en a jamais qu’une : elle est tenue à jour.

## Demander un paquet absent

**HibouFactory**, dans la barre du haut de la forge, sert les paquets pip, npm, Maven, NuGet, Cargo, Go, Debian, RPM et les images Docker. L’agent et les tests sont déjà réglés dessus.
Les dépôts git du miroir sont dans la forge, avec les autres.

S’il manque un paquet, Hibou prévient les administrateurs avec son nom et celui du projet qui le demande. Ils l’ajoutent au prochain bundle (chapitre 16).

# Partie C — Administrer

Les personnes, la surveillance, les sauvegardes, les mises à jour, la sécurité. Presque tout se fait aussi depuis la page d’administration.

# 11. Gérer les personnes

*Pour l’administrateur.* Une personne, une ou deux équipes, une place dans la file. Tout se règle depuis la page d’administration ou en une commande.

## Ajouter une personne

Dans la page d’administration, onglet **Personnes**, choisis **Ajouter**, seule ou plusieurs à la fois en CSV.

**Ou sur l’hôte de forge :**

```bash
./hibou comptes ajouter carole carole@hibou.lan doc,dev 2
```

| Équipe | Donne accès à |
| --- | --- |
| `doc` | chat, rédaction, documentation |
| `dev` | l’agent de code et les dépôts, en plus du chat |

Le dernier nombre est la priorité. Quand plusieurs demandes attendent, la plus petite passe d’abord ; à égalité, la première arrivée. Une réponse commencée n’est jamais
interrompue, et la complétion de code n’attend pas derrière les longues réponses.

Envoie à la personne l’adresse affichée à la fin, et son mot de passe initial par un autre moyen. Pendant ses 30 premiers jours, « Pour toi » lui propose la page **Pour
commencer** : ses outils, les pages à lire d’abord, la charte d’usage et trois questions à poser à Hibou.

Hibou refait cette page à chaque publication de la documentation. Pour choisir les pages à lire, ajoute `nouveaux: 1` à l’en-tête de la première, `nouveaux: 2` à la suivante. Sans
choix, elle liste les procédures. Une page réservée à une équipe n’y figure jamais. Pour tout écrire toi-même, crée `docs/nouveau.md` : Hibou n’y touche plus.

Le changement s’applique à forge, doc et dev en une minute environ, sans couper le chat. Si une VM est injoignable, la commande dit quoi lancer. Si elle n’a pas la même version que
le bundle, Hibou la met d’abord à jour, ce qui est plus long.

> **Conseil.** Sans accès à l’hôte, crée la personne dans Forgejo et ajoute-la à l’équipe `doc` ou `dev` : tout est prêt en 5 minutes. Passe ensuite par `hibou comptes` pour lui
> donner une priorité ou une clé personnelle.

## Changer ou retirer un accès

**Sur l’hôte de forge :**

```bash
./hibou comptes lister
./hibou comptes equipes carole dev
./hibou comptes priorite carole 1
./hibou comptes nouvelle-cle carole
./hibou comptes depart carole             # ce qui repose sur elle, rien ne change
./hibou comptes confier carole bob        # ses tickets et ses pages passent à bob
./hibou comptes retirer carole
```

- **Nouvelle clé** : à faire si la clé est perdue ou a été vue. L’ancienne cesse de marcher partout.
- **Retirer** : la connexion est bloquée, les dépôts et le travail sont gardés. Le chat redémarre une fois, dès que personne n’attend de réponse, pour fermer les pages
  déjà ouvertes par cette personne.

`./hibou comptes`, sans rien d’autre, ouvre un menu avec les mêmes choix.

## Préparer le départ d’une personne

Avant de retirer quelqu’un, regarde ce qui repose sur cette personne : `./hibou comptes depart carole`, ou sa fiche dans la page d’administration.

| Ce que Hibou montre | Ce que tu peux faire |
| --- | --- |
| tickets à son nom, pages dont elle est responsable | **Confier** : les tickets changent de main, les pages passent par une seule pull request à relire |
| pull requests de sa main, relectures attendues | les finir, les fermer ou changer de relecteur dans la forge |
| travail jamais poussé dans son espace de code | lui demander de le pousser avant de partir |
| dépôts personnels, tâches programmées dans le chat | transférer le dépôt dans Forgejo, refaire la tâche avec un autre compte |

Si la personne choisie n’a pas accès à un dépôt, ses tickets n’y changent pas de main, et la réponse le dit. `./hibou comptes retirer` montre la même liste et demande à qui confier le tout. Cela marche aussi pour un compte de
l’annuaire : confie d’abord, puis sors-le du groupe.

## Donner le rôle administrateur

Le compte administrateur de Hibou, `hibou-admin` sauf si tu as choisi un autre nom, voit tout et peut tout faire, conversations du chat comprises. Il est seul dans ce cas, et personne ne
peut lui retirer ses droits.

Il peut donner à d’autres un rôle administrateur **avec des limites** :

| Ouvert par le rôle | Réservé au compte administrateur de Hibou |
| --- | --- |
| page d’administration : personnes, mises à jour, secrets, composants, Hibou · Infra | donner ou retirer le rôle, afficher la clé d’une autre personne |
| supervision : modifier les tableaux | administration de Grafana et de Forgejo |
| alertes des serveurs | conversations du chat, export de sa base, fonctions Python |
| lecture de tous les dépôts de l’organisation ; `hibou-nuit`, sa carte et ses rapports, réservés à ce rôle | Proxmox |

**Sur l’hôte de forge :**

```bash
./hibou comptes administrateur carole oui     # « non » pour le retirer
```

Ou, connecté avec le compte administrateur de Hibou, depuis la fiche de la personne. Dans les deux cas, il faut taper l’identifiant pour confirmer.

- **Rôle donné** : la personne se déconnecte puis se reconnecte à la forge ; sinon, elle attend 50 minutes au plus.
- **Rôle retiré** : tout se ferme immédiatement, même si elle est connectée. Ses équipes et son travail ne changent pas.
- Pour retirer la personne elle-même, enlève-lui d’abord le rôle.

> **Attention.** Un accès `root` à forge ou à son hôte permet toujours de lire la base du chat. Garde-le aux personnes de confiance. `hibou diagnostic` signale tout autre compte
> propriétaire de l’organisation ou administrateur de Forgejo.

## Relier l’annuaire de l’entreprise

Avec un Active Directory, chacun utilise son compte habituel, et ses équipes suivent les groupes de l’annuaire. L’annexe C explique comment le relier.

## Remettre ses données à une personne

Une personne peut demander une copie de ce que Hibou garde sur elle (règlement général sur la protection des données, articles 15 et 20).

**Sur l’hôte de forge :**

```bash
./hibou comptes donnees carole
```

La personne ouvre la page d’accueil : « Pour toi » lui propose de télécharger l’archive pendant 7 jours. Elle seule peut le faire. L’archive contient :

- ses conversations avec Hibou et Hibou · Code, une page par conversation ;
- ses fichiers, souvenirs et notes ;
- ses tickets, pull requests et commentaires ;
- les lignes du journal d’accès à son nom ;
- les mêmes données en JSON, pour les reprendre dans un autre outil.

Ni mot de passe, ni clé, ni contenu partagé par d’autres. Si son compte est déjà bloqué, la commande indique le fichier à lui remettre. Pense à cette copie avant d’effacer.

## Effacer les données d’une personne

« Retirer » garde tout. Pour effacer définitivement ce qui est propre à une personne, retire-la, puis :

**Sur l’hôte de forge :**

```bash
./hibou comptes effacer carole
```

La commande montre ce qu’elle va faire et demande de taper l’identifiant.

| Où | Effacé | Gardé |
| --- | --- | --- |
| Chat | compte, conversations, fichiers, souvenirs, notes, évaluations, automatisations | bases, prompts et dossiers partagés, au nom de l’administrateur |
| Hibou · Code | espace de travail et conversations, **travail non poussé compris** | rien |
| Forgejo | compte et dépôt `poste-opencode` | commits, tickets et commentaires (auteur « Ghost ») |
| Supervision | compte Grafana | mesures par équipe, sans nom |

- Un compte Forgejo qui porte encore des dépôts personnels reste, bloqué : transfère-les ou supprime-les, puis relance.
- Si le compte Forgejo n’existe déjà plus, ajoute l’adresse : `./hibou comptes effacer carole carole@hibou.lan`.
- Le journal d’audit, sans contenu, est gardé 12 mois. Les sauvegardes gardent les données jusqu’à leur rotation : après une restauration, relance la commande.

## Limiter la durée des conversations

Par défaut, Hibou n’efface aucune conversation. Pour fixer une durée :

**Sur l’hôte de forge :**

```bash
./hibou conservation             # la durée en place
./hibou conservation 12          # effacer après 12 mois sans activité
./hibou conservation jamais      # tout garder
```

La durée s’applique après `./hibou mettre-a-jour forge`, puis chaque nuit à 3 h 30. Elle vaut pour toutes les conversations du chat, épinglées et archivées comprises, avec leurs fichiers
joints sauf s’ils servent ailleurs. Une note donnée à une réponse reste, sans la conversation. Hibou · Code n’est pas concerné.

> **Attention.** L’effacement est définitif. La commande annonce combien de conversations sont concernées ; préviens l’équipe avant de confirmer.

## Savoir qui a droit à quoi

| Service | Droits |
| --- | --- |
| Forgejo | équipes `doc`, `dev`, `relecture`, `administration` ; `Owners` pour le seul compte administrateur de Hibou. Organisation `hibou-equipes` : un dépôt par équipe, lu et écrit par elle et par les administrateurs. Organisation `hibou-administration` (dépôt `hibou-nuit`) : administrateurs seulement |
| Chat | modèles et bases communes pour tous ; conversations personnelles, visibles aussi du compte administrateur de Hibou |
| Agent de code | équipe `dev` et compte administrateur de Hibou, chacun sur son instance |
| Grafana | lecture pour tous, modification des tableaux pour `administration`, administration pour `Owners` |
| Proxmox | domaine de connexion `forgejo` ; le compte administrateur de Hibou y est administrateur |
| Modèles en direct | clé personnelle, avec la priorité de la personne |

# 12. Utiliser la page d’administration

*Pour l’administrateur.* Tout ce qui se fait d’habitude sur l’hôte Proxmox, depuis ton navigateur ou ton téléphone.

## L’activer une fois

**Sur l’hôte de forge :**

```bash
./hibou admin-web activer
```

Ouvre ensuite `https://accueil.<domaine>/admin/`. La phrase du bundle est alors gardée sur l’hôte, lisible par root seul ; `./hibou admin-web desactiver` détache la page et l’efface.

Si forge, doc et dev sont sur des hôtes différents, copie le même bundle sur chacun et lances-y la même commande. Chaque hôte ne prend alors que ce qui le concerne : la mise à jour de la VM qu’il porte
et, pour l’hôte de forge, tout le reste.

![La vue d’ensemble : ce qui demande ton attention, puis l’état de Hibou](../captures/administration/accueil.png)

## S’y retrouver

| Onglet | Ce que tu y fais |
| --- | --- |
| Vue d’ensemble | voir ce qui est à traiter, l’état des serveurs, des cartes et des sauvegardes, l’utilisation sur 7 jours |
| Personnes | ajouter, changer les équipes, la priorité, le rôle, la clé ; retirer |
| Serveurs | mettre à jour, contrôler, sauvegarder, choisir les composants, renouveler les secrets |
| Infra | valider ou refuser les changements préparés, arrêter Hibou · Infra (chapitre 14) |
| Maintenance | prévenir l’équipe |
| Demandes | suivre chaque demande et son compte rendu ; journal des accès |
| Avis | lire les avis et les idées de l’équipe |

En bas de la vue d’ensemble, **À activer** liste les protections que Hibou sait faire et qui sont encore coupées : sauvegarde, copie hors du cluster, alertes, fiche de secours, renouvellement des secrets, second administrateur. Chacune dit
ce que tu risques sans elle, et donne la commande ou l’onglet. La liste disparaît quand tout est en place.

La page montre des nombres, des dates et des noms d’outils, jamais le contenu d’un échange. Une valeur que Hibou ne mesure pas s’affiche « inconnu ».

## Gérer une personne

La fiche d’une personne règle ses équipes, sa priorité et sa clé. Le compte administrateur de Hibou y donne aussi le rôle administrateur, et peut afficher la clé ; chaque affichage est noté au
journal d’audit. Les comptes de l’annuaire y figurent aussi. Une personne retirée reste affichée, marquée « retiré (connexion bloquée) ».

![La fiche d’une personne : équipes, priorité, rôle et clé masquée](../captures/administration/personnes.png)

## Agir sur les serveurs

![L’onglet Serveurs : mise à jour, contrôles, sauvegardes, composants et secrets](../captures/administration/serveurs.png)

- **Mettre à jour** un serveur ou tous. Pour programmer, choisis l’heure, dans les 7 jours, et si l’équipe est prévenue dans le chat. « Annuler » retire la demande tant qu’elle n’est pas partie. Si l’hôte
  est éteint à l’heure dite, elle est refusée au-delà de 15 minutes : elle ne part jamais en retard sans toi.
- **Sauvegarder maintenant**, ou remettre une sauvegarde en tapant « restaurer » (chapitre 15). La page est coupée pendant l’opération ; le compte rendu y revient ensuite.
- **Renouveler les secrets** seuls tous les 30, 90 ou 180 jours, la nuit vers 5 h 30. Les clés personnelles ne changent pas. Si un serveur est injoignable ou qu’une sauvegarde tourne, c’est reporté d’une nuit.
- **Mesurer les performances** : en heures ouvrées, coche « Même en heures ouvrées ».

## Traiter les avis de l’équipe

L’onglet **Avis** montre d’abord ce qui bloque, puis ce que le plus de personnes demandent, et les pouces du chat sur 30 jours avec leurs commentaires, sans nom.

Pour classer un avis, ouvre son ticket et pose une étiquette : `tri/d’abord`, `tri/ensuite` ou `tri/plus tard`.

## Comprendre une demande en attente

La page ne touche jamais l’hôte. Elle signe ta demande et la pose dans une file. L’hôte vient la chercher toutes les 5 secondes, vérifie la signature et une liste fermée d’actions, exécute et renvoie le compte
rendu. Une demande de plus de 15 minutes est refusée, 6 heures pour une mise à jour, et une demande faite n’est jamais rejouée.

| Une demande reste « en attente » | Que faire |
| --- | --- |
| la page n’a pas été activée sur cet hôte | `./hibou admin-web activer` sur l’hôte |
| l’hôte n’est pas passé depuis plus de 3 minutes | vérifie qu’il est allumé et que le service `hibou-admin` tourne |

## Régler le chat et la documentation

| Pour | Où |
| --- | --- |
| changer les dossiers proposés à tous dans le chat | `dossiers.json`, à la racine de `hibou-docs` |
| montrer les modèles masqués « Documentation interne », « Sécurité » et « Import d’un document » | espace de travail du chat, compte administrateur de Hibou |
| ouvrir les demandes programmées à un groupe | Administration du chat, Utilisateurs, Groupes, « Automatisations » |
| voir les pages à revoir sans rien changer | `sudo hibou-inventaire --essai`, sur forge |

# 13. Surveiller Hibou

*Pour l’administrateur.* Hibou te prévient quand quelque chose ne va pas. Les tableaux servent à comprendre pourquoi.

## Recevoir les alertes

Les alertes arrivent dans **ntfy**, à l’adresse `alertes.<domaine>`. L’équipe y reçoit aussi les avis « PR à relire ».

| Sujet | Alertes |
| --- | --- |
| Services | service arrêté depuis 5 minutes, machine injoignable, contrôle en échec |
| Sauvegardes | sauvegarde en retard, copie hors cluster absente, essai de restauration en échec ou trop ancien |
| Cartes et modèles | carte à plus de 85 °C, attente longue, file bloquée, contexte saturé, modèles en recul après un changement |
| Disques | disque presque plein, erreur SMART |
| Contenu | plus de 30 % d’avis négatifs sur une semaine, pages à revoir |
| Développement | paquet absent du miroir, base de failles de plus de 60 jours |
| Sécurité | plus de 20 échecs de connexion en 5 minutes depuis une adresse, fichier de modèle modifié |

### Être prévenu si forge tombe

Ces alertes partent de forge : si elle s’arrête, elles se taisent. doc et dev la surveillent donc chaque minute et préviennent eux-mêmes, après 5 minutes sans réponse, puis à son retour.

1. Choisis doc ou dev, de préférence celui qui n’est pas sur le même hôte que forge.
2. Sur ton téléphone Android, installe l’application **ntfy** et abonne-toi au sujet `forge` avec le serveur `http://<adresse de doc ou dev>:8880`. Sur un ordinateur, ouvre cette adresse et garde l’onglet ouvert.
3. Vérifie, dans cette VM : `sudo hibou-secours essai` envoie un message d’essai.

Ce sujet se lit sans compte et ne dit que l’état de forge. Utilise bien l’adresse, pas un nom : le DNS de Hibou est sur forge.

> **À savoir.** Si un seul hôte porte toutes les VM et qu’il s’arrête, personne ne peut prévenir. Un iPhone ne reçoit rien en arrière-plan sans Internet.

Chaque lundi à 8 h, **« Hibou cette semaine »** résume l’usage, les évaluations, les sauvegardes et les alertes. Pour le lire à l’écran : `hibou semaine --afficher`, sur forge.

Le 1er de chaque mois à 7 h, le **bilan du mois** tient sur une page, à montrer à ta direction : usage du chat et de Hibou · Code, documentation publiée, disponibilité des services, alertes, électricité, et ce qu’il faut prévoir (disque bientôt plein, essai de restauration trop ancien). Chaque nombre est comparé au mois précédent. Aucun nom, aucun contenu. Le PDF se télécharge depuis la page d’administration, sous « Utilisation sur 7 jours ». Pour voir le mois en cours : `hibou bilan --afficher`, sur forge.

> **À savoir.** La disponibilité, les alertes et l’électricité portent sur les 30 derniers jours : la supervision ne garde pas plus. Un bilan demandé après coup n’a donc plus ces nombres, sauf s’il avait été fait en son temps.

## Comprendre une alerte

Quelques minutes après une alerte, Hibou envoie une **piste** aux administrateurs. Elle s’affiche aussi en haut de la page d’administration :

- la cause probable, en une ou deux phrases ;
- la ligne de journal qui l’indique ;
- deux ou trois points à vérifier.

Pour la trouver, il lit sur forge les journaux que l’alerte cite, les erreurs des autres services, les changements des deux derniers jours et votre procédure. Les mots de passe, les noms des personnes et le texte des
conversations sont retirés avant. Il ne répare rien et ne propose que de regarder.

> **À savoir.** Une cause sans ligne de journal pour la soutenir n’est pas affichée. Pour doc et dev, Hibou ne lit que les mesures, pas les journaux ; ceux de l’hôte Proxmox non plus. Si doc et dev sont arrêtés, aucun
> modèle ne peut répondre et l’alerte reste sans piste.

## Passer de l’alerte à la procédure

Chaque alerte se termine par un lien « Procédure ». S’il n’existe pas encore de page, Hibou propose de la rédiger avec toi. Une fois publiée, les prochaines alertes y mènent directement.

![Une alerte sans procédure : Hibou propose de la rédiger](../captures/charte-3/alerte-brume.png)

Pour relier une page existante, ajoute le nom de l’alerte à son en-tête : `alertes: [SauvegardeEnRetard]`. L’annexe G donne tous les noms.

## Choisir le bon tableau

Ouvre `supervision.<domaine>`.

| Tableau | Pour savoir |
| --- | --- |
| Vue d’ensemble | si les machines, les sauvegardes, les disques et les cartes vont bien ; derniers contrôles |
| LLM en direct | qui attend, combien de contexte est utilisé, à quelle vitesse les modèles écrivent |
| Évaluation des modèles | la note et la vitesse de chaque modèle, dans le temps |
| Agent de code | tickets confiés : faits, en échec, refusés, durée |
| Qualité des réponses | part d’avis positifs, raisons des avis négatifs, pages à compléter en premier |
| Usage par équipe | questions, temps de calcul, documents et pull requests sur 30 jours |
| Consommation électrique | puissance maintenant, énergie sur 24 h et 30 jours |
| Dev | durée des contrôles, pull requests en attente, failles et secrets par dépôt |

![« LLM en direct » : modèles chargés, file d’attente, contexte et débit](../captures/0.23.0/supervision-llm.png)

## Ce que Hibou compte, et ce qu’il ne lit pas

- **Notes du chat** : relevées toutes les 15 minutes, par modèle, sans le texte ni le nom. Hibou ne garde pas la copie de la conversation que le chat joint à chaque pouce ; les copies plus anciennes sont effacées
  à la mise à jour.
- **Usage par équipe** : aucun nom. Une équipe de moins de 3 personnes est regroupée dans « autres équipes », et ce groupe n’est montré qu’à partir de 3 personnes. Une personne de deux équipes compte dans les deux.
- **Page citée dans deux réponses mal notées en 30 jours** : elle rejoint le ticket « Pages à revoir ».

## Mesurer la consommation des serveurs

La puissance des cartes est relevée d’office. Hibou mesure, il ne bride jamais.

Pour le serveur entier, crée un compte **en lecture seule** sur sa carte d’administration (Redfish), puis :

**Sur chaque hôte concerné, en root :**

```bash
install -d -m 700 /etc/hibou
printf 'URL=https://<adresse de la carte d’administration>\nCOMPTE=<compte lecture seule>\n' > /etc/hibou/bmc.conf
read -rs -p "Mot de passe : " m && printf '%s\n' "$m" > /etc/hibou/bmc.secret && chmod 600 /etc/hibou/bmc.secret
```

Le relevé démarre à la mise à jour suivante. Si la carte a un certificat de ton autorité, ajoute `CA=/chemin/ca.pem` dans `bmc.conf`. Les heures où une machine est éteinte ne comptent pas.

# 14. Confier des tâches à Hibou · Infra

*Pour l’administrateur.* La nuit, Hibou lit ton infrastructure et t’écrit un rapport. Si tu le permets, il répare et prépare des changements. Rien ne s’ouvre sans toi.

## Choisir jusqu’où il va

| Niveau | Ce qu’il fait | Au départ |
| --- | --- | --- |
| 1. Lire | un rapport chaque matin, sans rien changer | dès l’activation |
| 2. Réparer | quelques actions sûres, permises une par une | fermé |
| 3. Préparer | un changement préparé la nuit, que tu appliques le matin | fermé |
| 4. Appliquer | les changements que tu as nommés, sans attendre | fermé |

> **À savoir.** Il n’existe pas d’action libre : tout vient d’une liste fermée, relue par une personne. `./hibou nuit arreter`, ou « Arrêt d’urgence » dans l’onglet Infra, coupe tout immédiatement.

## Recevoir le rapport du matin

**Sur l’hôte de forge :**

```bash
./hibou nuit activer          # accès Proxmox en lecture seule, de 1 h à 5 h
./hibou nuit ajouter          # déclarer un équipement
./hibou nuit essai            # une passe maintenant
```

Hibou lit le cluster Proxmox, les alertes, l’annuaire et les équipements déclarés, en SSH, en SNMP v2c ou par API. Le rapport est un ticket du dépôt `hibou-nuit`, annoncé par une notification : anomalies, changements depuis
la veille, puis actions proposées. Le dépôt garde l’historique des configurations. Il est dans l’organisation `hibou-administration` : seuls les administrateurs le lisent (chapitre 11).

Pour un équipement en SSH, crée un compte sans droit d’écriture et pose dessus la clé affichée par l’installation. Toute commande d’écriture est refusée avant l’envoi, et chaque lecture va au journal d’audit.

Pour un équipement lu par API, donne au moins un chemin qui rend son état, par exemple `/api/v1/etat`. Si le rapport le dit « illisible », il a répondu par une page web ou n’a pas de chemin : déclare-le de nouveau, sous le même nom.

`./hibou nuit plage 22:00-05:00` change l’horaire.

## Suivre ton parc matériel

Le fichier `PARC.md` du dépôt `hibou-nuit` liste chaque équipement déclaré : constructeur, modèle, numéro de série, version. En SSH, ajoute `show version` à ses commandes.

Dans le chat, cite un nom, un modèle ou un numéro de série : Hibou répond avec la ligne du parc, aux seuls administrateurs.

Chaque version est comparée à la base des vulnérabilités du NIST, apportée par le bundle. Le rapport annonce une seule fois une vulnérabilité grave, celles déjà exploitées d’abord.

| Mention | Ce qu’elle veut dire |
| --- | --- |
| possible | la version est concernée, peut-être pas ta configuration. L’avis du constructeur tranche |
| non vérifié | modèle ou version absent de la base. Ce n’est pas « aucune vulnérabilité » |

La base a l’âge du bundle, indiqué en tête du fichier. Une mise à jour la rafraîchit.

## Voir ton réseau

Dès qu’un équipement est déclaré, Hibou dessine chaque nuit la carte : équipements, câbles, appareils branchés sur chaque port. Elle est dans `RESEAU.md`, dépôt `hibou-nuit`.

Déclare de préférence tes switchs en SNMP, avec une communauté en lecture seule : une seule lecture donne tout. En SSH, le compte doit pouvoir lancer `show lldp neighbors detail`, `show ip arp` et `show mac address-table`.

Pour trouver aussi les appareils qui n’annoncent rien, autorise des plages :

**Sur l’hôte de forge :**

```bash
./hibou nuit balayage 10.0.0.0/24       # plusieurs plages : séparées par des virgules
./hibou nuit surveiller oui          # aussi chaque heure en journée
./hibou nuit balayage aucun          # tout refermer
```

Hibou envoie un ping et regarde quelques ports, sans rien y écrire et sans essayer de mot de passe.

> **Attention.** N’autorise pas un réseau d’automates ou d’appareils médicaux : certains supportent mal un balayage. Préviens la personne qui surveille les intrusions.

Ensuite, demande dans le chat :

| Tu demandes | Hibou répond |
| --- | --- |
| « Où est branché 10.0.0.7 ? », un nom ou une adresse MAC | le switch, le port et la date du relevé |
| « Qu’est-ce qui tombe si je coupe sw2 ? », ou un de ses ports | les appareils qui n’atteindraient plus le reste du réseau |
| « Quelles adresses sont libres ? » | les adresses libres et en conflit de chaque plage. Vérifie aussi la plage de ton serveur DHCP |

Seuls les administrateurs ont ces réponses. Un appareil inconnu est signalé avec son port. Un téléphone qui change d’adresse à chaque connexion peut revenir comme inconnu.

## Corriger et prévoir

Le rapport du matin a une partie « À corriger et à prévoir ». Le détail est dans `SUIVI.md`.

| Ce que Hibou signale | Ce que tu en fais |
| --- | --- |
| Telnet ouvert, communauté SNMP d’usine, page web sans chiffrement, mot de passe réversible | la correction est écrite à côté ; Hibou ne l’applique pas |
| un port allumé et vide depuis 30 jours | coupe-le, ou demande-le par un ticket « à préparer » |
| un disque, une mémoire ou un switch bientôt plein, avec la date prévue | agrandis avant. Il faut 14 nuits de mesures |

**Un switch est en panne ?** Ouvre `remplacement/<nom>.md` : la dernière configuration, prête à poser, la marche à suivre et les câbles à rebrancher. Il faut que Hibou lise ce switch en SSH, avec `show running-config`.

## Le laisser réparer

| Action | Ce que fait Hibou |
| --- | --- |
| `relancer-conteneur` | relance un conteneur de Hibou arrêté sur une erreur, jamais un conteneur arrêté exprès |
| `relancer-tache` | relance une tâche de Hibou en échec ; la copie hors cluster est relancée 20 minutes après un échec |
| `nettoyer-disque` | au-delà de 85 % sur forge : images sans étiquette, cache, journaux de plus de 14 jours |
| `relancer-sauvegarde` | relance une sauvegarde Proxmox ratée dans les dernières 24 h |

**Sur l’hôte de forge :**

```bash
./hibou nuit actions relancer-conteneur,relancer-tache
./hibou nuit actions aucune          # retour à la lecture seule
```

Une action se fait dans la plage horaire, une fois par cible et par nuit. Le rapport les liste sous « Fait seul cette nuit », réussies ou non.

## Lui faire préparer un changement

Pour l’activer :

**Sur l’hôte de forge :**

```bash
./hibou nuit preparer oui
./hibou nuit ecriture sw1 hibou-ecriture      # compte d’écriture de sw1
```

Le compte d’écriture a sa propre clé, `/srv/hibou/nuit/cle_ssh_ecriture.pub` sur forge, à poser sur l’équipement. Elle ne sert qu’après ta validation.

Ensuite, pour chaque changement :

1. Ouvre un ticket dans `hibou-nuit` : « Mets le port Gi1/0/5 de sw1 sur le VLAN 30 (téléphones) ». Pose l’étiquette **à préparer**.
2. La nuit, Hibou lit la configuration et ta documentation, choisit une action de la liste et calcule lui-même la différence et le retour arrière.
3. Le matin, ouvre l’onglet **Infra** : relis la différence, le risque et le retour arrière.
4. Choisis **Appliquer** ou **Refuser**. Hibou relit l’équipement avant et après. S’il a changé depuis la nuit, la proposition est périmée ; si le contrôle échoue, le retour arrière part seul.

![L’onglet Infra : la différence, le retour arrière, Appliquer ou Refuser](../captures/administration/infra.png)

**Plusieurs switchs à la fois.** « Crée le VLAN 30 et fais-le passer jusqu’à sw3 » devient une seule proposition en plusieurs étapes, douze au plus. Hibou relit tout avant de commencer. Si une étape échoue, il annule
les précédentes. Une telle suite attend toujours ton accord. Si forge s’arrête au milieu, le rapport le dit : `./hibou nuit annuler <numéro>` défait tout.

Le résultat et ton nom vont au ticket et au journal d’audit. `./hibou nuit appliquer <numéro>` fait la même chose depuis l’hôte ; `refuser` aussi.

## Le laisser appliquer seul

Dans l’onglet Infra, « Ce qu’il peut faire seul » règle chaque action sur **Seul** ou **Attendre mon accord**. Une action à risque élevé n’est jamais appliquée seule par une règle générale.

Le matin, l’onglet montre chaque changement fait seul, avec **Revenir en arrière**. Pour une règle par équipement, voir l’annexe F.

## Lui apprendre tes habitudes

Avant de préparer, Hibou cherche dans `hibou-docs` et `materiel` comment ce matériel se règle, et cite les pages dans le ticket. Pour d’autres dépôts :

**Sur l’hôte de forge :**

```bash
./hibou nuit docs hibou/hibou-docs,hibou/materiel,equipe/reseau
```

`./hibou nuit docs aucun` ferme cette lecture.

Une page dit comment faire, jamais quoi faire : elle ne donne aucun droit. Si une page n’a pas été relue, le changement attend ton accord, même avec une règle « seul ». Les pages réservées à une équipe ne sont pas lues.

Si une action ou une sorte d’équipement lui manque, Hibou la décrit dans une pull request. Tu la relis une fois, elle rejoint la liste. L’annexe F donne la liste des actions et un exemple.

## Tout révoquer

**Sur l’hôte de forge :**

```bash
./hibou nuit revoquer
```

La commande arrête Hibou · Infra, supprime ses accès Proxmox et détruit ses clés. Retire ensuite ses comptes des équipements. Pour repartir : `./hibou nuit activer`, puis pose les nouvelles clés.

# 15. Sauvegarder et restaurer

*Pour l’administrateur.* Forge est sauvegardée chaque nuit, et la sauvegarde est essayée chaque mois. Tu n’as rien à lancer, seulement à regarder les alertes.

## Ce qui est sauvegardé

| Quoi | Quand | Gardé |
| --- | --- | --- |
| La VM forge entière : dépôts, chat, comptes, réglages | chaque nuit à 3 h | 7 jours et 4 semaines |
| Une copie de Forgejo, sur forge | chaque nuit à 2 h | 14 jours |
| Une copie chiffrée **hors du cluster**, si tu l’actives | chaque nuit à 4 h 30 | selon le serveur de sauvegarde |

doc et dev ne sont pas sauvegardées : elles se refont depuis le bundle.

> **Conseil.** Range les sauvegardes sur un autre disque que les VM, et active la copie hors cluster (annexe D). Elle seule survit à un incendie ou à un rançongiciel.

Une alerte part au-delà de 26 heures sans sauvegarde réussie. Pour sauvegarder tout de suite : `./hibou sauvegarder` sur l’hôte de forge, ou « Sauvegarder maintenant » dans l’onglet Serveurs.

## Restaurer forge

> **Attention.** Tout ce qui a été fait dans forge depuis la sauvegarde sera perdu : dépôts, tickets, conversations.

1. Lance la restauration. Hibou propose les sauvegardes, la plus récente d’abord.

    ```bash
    ./hibou restaurer
    ```

2. Lis la date et ce qui sera perdu, puis tape « restaurer ».
3. Attends la fin. Hibou sauvegarde d’abord l’état actuel, remet la VM, puis la réaligne sur le bundle : version, secrets, comptes, annuaire.

Tu t’es trompé de sauvegarde ? Restaure celle que Hibou vient de faire. Mesuré : 11 minutes pour 22 Go, puis 4 minutes de démarrage.

| Cas particulier | Commande, sur l’hôte de forge |
| --- | --- |
| choisir une sauvegarde précise (`pvesm list <stockage>`) | `HIBOU_SAUVEGARDE=<volid> ./hibou restaurer` |
| la VM n’a plus de disque à sauvegarder d’abord | `HIBOU_SANS_SECURITE=1 ./hibou restaurer` |

Avec la haute disponibilité, Hibou met le gestionnaire du cluster en attente le temps de la restauration, puis le remet comme avant.

## Récupérer un seul dépôt

La copie de nuit de Forgejo contient chaque dépôt.

**Sur forge :**

```bash
sudo python3 - /srv/forgejo/data/sauvegardes/forgejo-<date>.zip <dépôt> <<'P'
import sys, zipfile
z = zipfile.ZipFile(sys.argv[1]); d = f"repos/hibou/{sys.argv[2]}.git/"
z.extractall("/tmp/recup", [n for n in z.namelist() if n.startswith(d)])
P
git clone /tmp/recup/repos/hibou/<dépôt>.git /tmp/recup/clone
```

Pousse ensuite `/tmp/recup/clone` vers un nouveau dépôt créé dans Forgejo, et efface `/tmp/recup`.

## Vérifier que la sauvegarde marche

Le premier dimanche du mois à 5 h, Hibou restaure la dernière sauvegarde dans une VM temporaire, réseau débranché. Il vérifie que Forgejo et le chat répondent, contrôle chaque dépôt et compare le nombre de comptes, dépôts, tickets,
conversations et fichiers à celui de forge. S’il en manque plus de la moitié, l’essai échoue. La VM est ensuite détruite.

Pour le lancer toi-même, en 10 à 30 minutes et sans gêner personne :

**Sur l’hôte de forge :**

```bash
./hibou essai-restauration
```

Il lui faut 8 Go de mémoire libre au plus, et de la place sur le stockage de forge, ou sur un autre stockage de VM. Il laisse toujours un dixième du stockage libre ; s’il manque de la place partout, il dit combien. Résultats : `./hibou diagnostic`, et l’historique dans
`/var/lib/hibou/essais-restauration.tsv`. Une alerte part après un échec, ou après 40 jours sans essai réussi. Journal : `journalctl -u hibou-essai-restauration`.

## Imprimer la fiche de secours

Ce manuel et ta documentation sont sur forge : le jour où elle est en panne, tu ne peux plus les lire. La fiche de secours tient en deux pages : où est chaque serveur, dans quel ordre tout rallumer, et quelle commande lancer selon la panne.

**Sur un hôte Proxmox :**

```bash
./hibou fiche-secours             # /root/hibou-fiche-secours-AAAAMMJJ.pdf
```

1. Imprime-la en deux exemplaires : un près des serveurs, un au coffre.
2. Remplis le tableau à la main : où est la phrase de passe du bundle, où est le disque, qui appeler. Hibou ne connaît pas ces réponses et n’écrit aucun secret dans la fiche.
3. Refais-la après un changement de serveur, d’adresse ou de stockage.

Si forge est déjà éteinte, la fiche sort en texte (`.md`) au lieu du PDF.

## Tout reconstruire après un sinistre

Le cluster ou son stockage est perdu, et tu avais activé la copie hors cluster : suis l’annexe D, « Reconstruire forge ».

# 16. Mettre à jour

*Pour l’administrateur.* Une mise à jour garde un retour en arrière. Si elle échoue, le serveur revient seul à l’état d’avant.

## Mettre à jour Hibou

1. Sur la machine connectée, avec le même disque, télécharge la nouvelle version et choisis « La garder » au menu.

    ```bash
    ./hibou telecharger /mnt/hibou/bundle
    ```

2. Sur l’hôte, contrôle le bundle.

    ```bash
    ./hibou verifier
    ```

3. Mets à jour forge, puis doc, puis dev.

    ```bash
    ./hibou mettre-a-jour forge       # puis doc, puis dev
    ```

4. Contrôle.

    ```bash
    ./hibou diagnostic                # sur chaque hôte
    ./hibou essai                     # sur l’hôte de forge
    ```

5. Préviens l’équipe : chacun relance l’installateur sur son poste (chapitre 5). Puis relis et fusionne chaque pull request « mise à jour des outils ».
   Il peut y en avoir une dans `hibou-docs`, `hibou-avis`, `modele-projet` et chaque `modele-<langage>`. La fin de la mise à jour de forge et `./hibou diagnostic` en donnent la liste, avec le lien et ce qui reste éteint sans elle. Hibou ne les fusionne jamais seul.
   Un projet déjà créé garde sa propre CI : quand il en a besoin, l’agent propose le changement dans sa pull request et le dit.

Seul ce qui a changé est copié. Comptes, dépôts, conversations et sessions sont gardés. Si un hôte porte plusieurs VM, `./hibou mettre-a-jour tout` les enchaîne avec une seule phrase de passe. Tu peux aussi programmer la mise à jour depuis la page
d’administration (chapitre 12).

> **Conseil.** Sur un réseau lent ou un petit disque, ne transporte que la différence : voir l’annexe E. Elle explique aussi comment partager un seul bundle entre tous les hôtes.

## Revenir en arrière

Avant chaque mise à jour, Hibou prend un instantané de la VM. À la fin, il contrôle que les services répondent et que les cartes sont vues, et crée une petite image si la création d’images est installée. **Si le contrôle échoue, la VM revient seule à l’état
d’avant** : une notification part, et le compte rendu est dans `/var/log/hibou/`.

Tu découvres un problème plus tard ? Reviens toi-même, vite :

**Sur l’hôte de la VM :**

```bash
./hibou revenir forge                 # ou doc, ou dev
```

> **Attention.** Ce qui a été fait depuis la mise à jour est perdu. Pour forge : dépôts, tickets, comptes et conversations. Exporte d’abord ce qui compte.

Si tu reviens sur doc ou dev mais pas sur forge, le chat peut citer des modèles qui n’existent plus : reviens aussi sur forge, ou remets-la à jour.

| À savoir sur l’instantané | |
| --- | --- |
| Un seul par VM | `hibou-avant-maj`, remplacé à chaque mise à jour |
| Il prend de la place | un changement de modèle peut doubler la place occupée ; `qm delsnapshot <vmid> hibou-avant-maj` la libère |
| Stockages compatibles | LVM-thin, ZFS, Ceph ; NFS ou dossier avec des disques en qcow2 |
| Il ne remplace pas la sauvegarde | il est sur le même stockage que la VM |

## Changer de cartes ou de modèles

1. Sur la machine connectée, relance `./hibou telecharger` et choisis « Changer seulement les cartes et les modèles ».
2. Sur l’hôte du serveur concerné, lance `./hibou mettre-a-jour doc` ou `dev`.

L’ancien modèle est gardé s’il reste 10 Go libres. Hibou compare ensuite les notes : si elles baissent nettement, l’alerte « Modèles en recul » arrive. Pour remettre les anciens :

**Sur l’hôte du serveur concerné :**

```bash
./hibou revenir-modeles doc           # ou dev
```

La mise à jour suivante remettrait les modèles du bundle : change-les d’abord au menu. Pour comparer un nouveau modèle avant de l’adopter, voir l’annexe A.

## Ajouter un paquet à HibouFactory

1. Ajoute-le à la liste voulue du dossier `miroir.d/` : `maven-packages.txt`, `nuget-packages.txt`, `cargo-crates.txt`…
2. Relance `./hibou telecharger`, puis `./hibou mettre-a-jour forge`.

La sélection de départ, à compléter ou élaguer :

| Groupe | À quoi il sert |
| --- | --- |
| Python, web et API | sites et API : FastAPI, Django, Flask, envoi de fichiers, contrôle des adresses électroniques |
| Python, données et bases | valider des données, parler à PostgreSQL, MySQL et Redis |
| Python, calcul et fichiers | tableaux, graphiques, Excel, Word, PDF, Parquet |
| Python, outils | ligne de commande, réglages, journaux |
| Python, infra et sécurité | piloter équipements réseau, Proxmox, Windows et annuaire ; chiffrement et mots de passe |
| Python, tests et qualité | tests, mise en forme, types |
| npm, langage et outils | TypeScript et contrôle du code |
| npm, interfaces | React, Vue, Vite et feuilles de style |
| npm, serveurs et utilitaires | API Node, bases de données, dates, journaux |
| npm, tests | tests du code et des composants React |
| Maven, NuGet, Cargo, Go | tests, JSON, journaux et outils courants de Java, .NET, Rust et Go |
| Images Docker | Python, Node, Nginx, PostgreSQL, MariaDB, Redis et systèmes de base |

Une nouvelle version peut enrichir la sélection de départ. Une liste que tu as changée est gardée : `telecharger` nomme alors ce qui lui manque, à ajouter si tu en as besoin.

## Prévenir l’équipe

Chaque mise à jour affiche un bandeau dans le chat et envoie une notification, puis les retire à la fin. Si elle s’arrête en route, le bandeau reste.

Pour prévenir à l’avance, utilise l’onglet **Maintenance** de la page d’administration.

**Ou sur l’hôte de forge :**

```bash
./hibou maintenance annoncer "Ce soir de 20 h à 21 h : mise à jour de Hibou."
./hibou maintenance                   # l’annonce en cours
./hibou maintenance retirer           # c’est fini
```

Une annonce posée à la main se retire à la main. Les autres bandeaux du chat ne sont jamais touchés.

## Redémarrer doc ou dev

> **Attention.** N’utilise jamais « Redémarrer » ni `reboot` sur une VM qui a une carte : la carte peut rester dans un mauvais état, et l’hôte planter. Arrête la VM, puis démarre-la.

**Sur l’hôte de la VM :**

```bash
qm shutdown <vmid>
qm start <vmid>
```

Hibou suit la même règle quand une mise à jour change le noyau ou le pilote NVIDIA.

# 17. Assurer la sécurité et la conformité

*Pour l’administrateur.* Ce que Hibou protège d’office, ce que tu dois surveiller, et les preuves à montrer à un auditeur.

## Ce que Hibou fait d’office

- **Réseau** : aucune VM ne sort sur Internet. Tout passe par forge, chiffré, avec un certificat de l’autorité interne. doc et dev ne répondent qu’à forge.
- **Secrets** : chiffrés dans le bundle avec ta phrase de passe, jamais affichés.
- **Code et documents** : la branche `main` est protégée partout, administrateurs compris.
- **Droits réduits** : conteneurs et services sans privilège inutile, SSH par clé seulement dans les VM.
- **Versions figées** : chaque image, modèle et paquet est fixé dans `versions.lock`. `./hibou verifier` contrôle toutes les empreintes, et les modèles sont comparés chaque mois au bundle signé.

- **Poste piloté à distance** : l’agent n’écoute que sur le poste, avec un mot de passe tiré à chaque lancement. Forge ne permet au poste que son tunnel.

`docs/bonnes-pratiques.md` reprend ce que demandent les éditeurs et les agences, et ce que Hibou en fait.

## Renouveler les secrets

Quelqu’un a pu voir un secret, dans un journal ou une capture ? Renouvelle tout :

**Sur l’hôte de forge :**

```bash
./hibou renouveler-secrets
```

Les clés, les jetons et les secrets de connexion changent sur forge, doc, dev et dans les copies du bundle. Le compte rendu est dans `/var/log/hibou/secrets-<date>.txt`. Il te reste à changer à la main les mots de passe des personnes et de l’administrateur, et la phrase du
bundle.

Les postes (OpenCode, VSCodium et Continue) gardent l’ancienne clé personnelle et sont refusés : chaque personne relance la
commande d’installation du poste. Son jeton de forge enregistré évite de redonner ses identifiants ; réglages et sessions sont gardés.
Le renouvellement régulier (`auto`) garde les clés personnelles : les postes n’ont alors rien à faire.

Pour le faire régulièrement, sans toucher aux clés personnelles : `./hibou renouveler-secrets auto 90`, ou l’onglet Serveurs. `non` l’arrête.

## Lire le journal d’audit

Le journal dit **qui a fait quoi et quand**, jamais ce qui a été écrit : connexions et échecs, activité de la forge, droits donnés ou retirés, nombre de réponses par personne et par modèle, commandes d’administration.

**Sur l’hôte ou sur forge :**

```bash
hibou audit              # 7 derniers jours
hibou audit 30 emma      # 30 jours, une personne
```

Il est tenu dans `/srv/hibou/audit`, un fichier par mois, en ajout seul : rien ne s’efface ni ne se réécrit sans lever d’abord cette protection. Il est gardé 12 mois et part avec la copie hors cluster.

## Remettre un dossier de conformité

Hibou tient un dossier qui reprend les dix mesures de **NIS2** (article 21), les 42 mesures du guide d’hygiène de l’**ANSSI**, le **règlement européen sur l’IA** et la fiche de traitement **RGPD**. Pour chaque mesure : ce que fait Hibou, la preuve relevée à l’instant, et ce qui reste à la charge de l’entreprise.

Le 1er du mois à 6 h, il propose la page à jour dans `hibou-docs`. Relis, complète les « À compléter », fusionne. Pour l’avoir tout de suite, avec un PDF daté :

**Sur l’hôte de forge :**

```bash
hibou conformite --pdf       # /root/hibou-conformite-AAAAMMJJ.pdf
```

Avec le premier dossier, Hibou propose aussi une **charte d’usage de l’IA** (`docs/conformite/charte-ia.md`) : ce que chacun peut confier à l’IA, ce qui reste à sa charge, quand le dire, ce qui est interdit, ce que l’entreprise voit. Une page à
adapter, avec quelques « À compléter ». Une fois fusionnée, elle est à toi : Hibou n’y touche plus, et le dossier dit seulement s’il reste des passages à compléter.

> **À savoir.** Le dossier aide à préparer un audit. Il ne vaut ni certification, ni avis juridique.

# Partie D — Dépanner

Partir de ce que tu vois, trouver quoi faire, et savoir demander de l’aide.

# 18. Résoudre un problème

*Pour l’administrateur, et pour tous au début.* Cherche ton symptôme dans les tableaux. S’il n’y est pas, le diagnostic le trouvera souvent.

## Dans le chat et l’agent

| Ce que tu vois | Que faire |
| --- | --- |
| « Le serveur doc ne répond pas » | la VM est arrêtée ou redémarre : attends quelques minutes, puis préviens l’administrateur |
| Le chat est lent avec Hibou · Code | l’agent écrit une longue réponse, servie d’abord : attends ton tour |
| Hibou annonce une recherche et s’arrête | écris « vas-y » |
| Une image jointe n’est pas lue | le modèle installé ne voit pas les images (chapitre 6) |
| Relecture « impossible » sur une pull request | le modèle n’a pas pu répondre : fais relire par une personne |
| L’agent ne trouve pas un paquet | il manque à HibouFactory : demande à l’administrateur de l’ajouter (chapitre 16) |
| `Tab` ne change plus de mode dans Hibou · Code | c’est `Maj + Tab` depuis la 0.35.0 |
| `/remote copier` est refusé, « relance l’installateur » | ton poste a l’ancien OpenCode : relance l’installateur (chapitre 5) |
| `/remote` ne se connecte pas | il réessaie seul ; vérifie que le poste a un client SSH et atteint le port 22 de forge |

## Sur les serveurs

| Ce que tu vois | Que faire |
| --- | --- |
| Tu ne sais pas ce qui ne va pas | `./hibou diagnostic` sur chaque hôte |
| Une étape d’installation échoue | lis le message, corrige, relance la même commande ; `HIBOU_SAUTER=vm,copie` saute des étapes |
| « Service(s) qui redémarrent en boucle » | `docker compose -f /srv/forgejo/compose.yaml logs --tail 50 <service>` sur forge |
| doc ou dev ne répond pas | `qm status <vmid>`, puis `./hibou diagnostic` sur son hôte |
| La création d’images ne marche plus | `./hibou diagnostic` sur l’hôte de doc ; si la carte a été retirée au conteneur : `sudo docker restart hibou-doc-comfyui-1` dans doc |
| Une mise à jour a tout cassé | `./hibou revenir <rôle>` sur l’hôte de la VM (chapitre 16) |
| Forge est perdue, ou des données effacées | `./hibou restaurer` sur l’hôte de forge (chapitre 15) |
| « Je ne peux pas prendre d’instantané » | le disque est en raw sur NFS ou un dossier : passe-le en qcow2 (« Déplacer le disque » dans Proxmox). Sans filet : `HIBOU_INSTANTANE=non ./hibou mettre-a-jour <rôle>` |
| Un secret a pu être vu | `./hibou renouveler-secrets` (chapitre 17) |
| Une demande de la page d’administration reste en attente | chapitre 12, « Comprendre une demande en attente » |

## Demander de l’aide

**Sur l’hôte qui porte la machine en panne :**

```bash
./hibou diagnostic --panne
```

En 1 à 5 minutes, Hibou écrit `/root/hibou-panne-<date>.txt`, un fichier fait pour être envoyé : diagnostic, état des cartes et des conteneurs, dernières tâches Proxmox, comptes rendus de mise à jour, erreurs des journaux, et une image d’essai si la création d’images est installée.

- Les secrets sont retirés ; s’il en reste un connu, le fichier n’est pas écrit.
- Personnes, dépôts, adresses et machines deviennent des repères : `personne-1`, `depot-2`, `ip-forge`.
- Les conversations ne sont jamais lues.

> **Attention.** Relis le fichier avant de l’envoyer : une forme inattendue peut toujours passer. Et n’envoie pas le diagnostic simple, qui montre les adresses et les noms des machines.

## L’hôte s’arrête sur « Fatal hardware error »

Le message complet est « GHES: Fatal hardware error ». C’est le serveur qui signale une erreur matérielle, souvent sur le bus d’une carte. Ce n’est pas un défaut de Hibou.

1. Redémarre l’hôte, puis la VM si elle ne repart pas seule : `qm start <vmid>`.
2. Dans la VM, vérifie la carte avec `nvidia-smi`, puis demande une image dans le chat si cette fonction est installée.
3. Consulte le journal matériel du serveur et, sur l’hôte :

    ```bash
    journalctl -k -b -1 | grep -iE 'GHES|AER|vfio'
    ```

Si l’erreur revient, fais contrôler la carte, sa carte réhausse ou son emplacement par le support matériel.

# Annexes

Les détails techniques, les cas particuliers et les listes complètes. À ouvrir quand tu en as besoin.

# Annexe A. Modèles et performances

*Pour l’administrateur.* Quel modèle tourne où, comment Hibou choisit ses réglages, et comment essayer un nouveau modèle sans risque.

## Choisir entre deux modèles de code

Au palier 96 Go, dev propose deux modèles. La préparation du bundle demande lesquels télécharger : le premier, le second ou les deux. Avec les deux, un seul est chargé à la fois ; tu passes de l’un à l’autre dans l’agent ou dans le chat, en quelques dizaines de secondes.

## Essayer un modèle candidat

La préparation du bundle peut ajouter, à côté du modèle en place, celui qui pourrait le remplacer. Rien ne change à l’installation.

| Palier | En place | Candidat | Place dans le bundle |
| --- | --- | --- | --- |
| 16 Go | Qwen3.8 27B IQ3 | Qwen4 35B-A3B IQ2 (64k) | 34 Go |
| 24 Go | Qwen4 35B-A3B IQ4 (64k) | Qwen4 35B-A3B IQ3 (256k) | 36 Go |
| 96 et 128 Go | Qwen3.8-Flash-Next Q4 | NemoChonk Nano 95B Q8 | 58 Go |
| Images, dès 8 Go | SDXL | Z-Image-Turbo | 12 Go |

Aux paliers 16 et 24 Go, 22 Go de ces fichiers sont une table lue sur le disque de la VM pendant la réponse : mets ce disque sur un SSD.

**Le soir, sur l’hôte du serveur concerné :**

```bash
./hibou comparer-modeles dev              # ou doc, ou images
./hibou comparer-modeles-annuler dev      # remet le modèle d’avant
```

En une à trois heures, les deux modèles font le même travail sur tes cartes. Le candidat est adopté s’il ne perd rien :

- un contexte au moins aussi grand, avec 1 Go de mémoire libre ;
- une qualité au moins égale dans chaque famille de tâches ;
- au moins 80 % du débit, et 125 % du temps total au plus.

Sinon, ou si la comparaison est coupée, le modèle en place revient. Pour les images, Hibou te donne huit fichiers et tu choisis. Le projet n’a pas encore mesuré ces candidats. Au palier dev 8 Go il n’y en a pas : Ornith 1.5 9B, essayé, fait moins bien que Qwen3.5 9B (62 % contre 79 % en code).

## Comprendre la complétion de code

| Mémoire de dev | Complétion |
| --- | --- |
| 4 Go | 1.5B, sur le processeur |
| 8 à 24 Go | 0.5B (1.5B dès 12 Go) |
| 32 à 96 Go | 7B, avec le 3B en repli |
| 128 Go | 7B |

De 32 à 96 Go, Hibou contrôle le 7B sur ta vraie carte à chaque installation ou mise à jour. Il le garde si, modèle principal chargé :

- il reste 1 Go de mémoire libre ;
- une longue réponse et des complétions passent en même temps sans erreur ;
- il répond en 1 seconde au plus, ou pas plus lentement que le 3B.

Sinon, le 3B revient seul, sans faire échouer la mise à jour. Un contrôle interrompu laisse aussi le 3B. Le choix et les chiffres sont dans l’onglet Serveurs, dans le diagnostic et dans `/srv/hibou/completion` sur dev.

Sur 100 exemples, le 7B donne 34 lignes exactes et le 3B 26. Dans le bundle, le 7B prend 8,1 Go (Q8, à 48 et 64 Go) ou 6,3 Go (Q6_K, à 32 et 96 Go), le 3B 3,3 Go.

## Répartir les demandes entre doc et dev

Quand doc et dev servent le même modèle (doc en 24 Go, dev en 48 Go), une demande à « Hibou » part sur dev si sa carte est libre. Hibou · Code y garde toujours la priorité.

Restent sur doc : les demandes avec une image, et les conversations trop longues pour dev. Une réponse commencée va à son terme. Le graphique « Demandes Hibou par serveur » montre la répartition ; `HIBOU_RENFORT=0` la coupe.

## Ce que Hibou règle et mesure seul

À chaque changement de modèle, Hibou essaie deux options du moteur : **MTP**, qui écrit plusieurs mots à la fois, et **tensor**, qui fait calculer les cartes ensemble. Il garde ce qui écrit au moins 5 % plus vite sans rien faire perdre. Le résultat est dans le compte rendu et le diagnostic.

`hibou bench` mesure, pour chaque modèle :

- la vitesse de lecture et d’écriture, et le temps du premier mot, à 4k, 32k, 128k et près du contexte maximal ;
- le contexte réellement servi et la mémoire occupée ;
- la répartition entre doc et dev ;
- la recherche dans les documents, sur un petit jeu fixe.

## Installer la création d’images

La création d’images (ComfyUI) demande une carte à elle seule : 8 Go ou plus pour SDXL ou Z-Image-Turbo en 1024 × 1024, moins pour Stable Diffusion 1.5 en 512 × 512. Une des cartes de doc peut aussi lui être donnée, s’il en a au moins deux. Le choix se fait au menu (annexe B).

## Vérifier les licences

| Modèle | Licence |
| --- | --- |
| Qwen4, Z-Image-Turbo, Qwen2.5-Coder 7B | Apache 2.0 |
| Qwen2.5-Coder 3B | Qwen Research, usage non commercial |
| NemoChonk Nano | gratuite sous un milliard de dollars de revenus annuels, hors vente du modèle comme service |

Les fiches d’équipements livrées viennent de la bibliothèque publique de NetBox, versée au domaine public (CC0). Aucun PDF de constructeur n’est livré.

Les paquets de HibouFactory gardent chacun leur licence, lisible dans le paquet. Ceux ajoutés en 0.35.0 sont tous libres, dépendances comprises : MIT, BSD, Apache 2.0, ISC et Unlicense.

Le 7B vient du dépôt `mradermacher/Qwen2.5-Coder-7B-GGUF`, à une révision figée dans `versions.lock`.

# Annexe B. Questions du menu de préparation

*Pour l’administrateur.* Ce que demande `hibou telecharger`, dans l’ordre, avec une réponse conseillée.

## Serveurs et réseau

| Question | Réponse conseillée |
| --- | --- |
| Serveurs d’IA | doc et dev, ou un seul |
| Domaine | `hibou.lan` |
| Réseau, passerelle | `10.99.0.0/24` ; passerelle vide si le réseau n’en a pas |
| Pont, VLAN | `vmbr1`, VLAN vide |
| Adresses de forge, doc, dev | `10.99.0.10`, `10.99.0.20`, `10.99.0.30` |
| Adresses des hôtes de doc et de dev | la même si tu n’as qu’un hôte |
| Numéros de VM | `210`, `220`, `230` |
| Disques | 200, 400 et 600 Go |
| Mémoire et cœurs de forge | 32 Go, 8 cœurs |
| Stockages | un pour les VM, un pour les sauvegardes |
| Clavier des VM | AZERTY français ; aussi AZERTY belge, QWERTZ suisse romand, QWERTY |

## Cartes et modèles

| Question | Réponse conseillée |
| --- | --- |
| Cartes de doc et de dev | modèle exact et nombre ; le palier conseillé suit |
| Carte de recherche | « Oui » si l’hôte de doc a une petite carte en plus, même identique à celle des images |
| Création d’images | « Non », ou une carte dédiée |

## Contenu

| Question | Réponse conseillée |
| --- | --- |
| Composants | tout ce qui est coché d’office ; les dépendances se règlent seules |
| Miroir | tes versions de Python, tes paquets pip et npm, tes dépôts git, tes images Docker |
| Documentation de sécurité | « Toutes », environ 420 Mo, ou source par source ; tes propres textes en plus |
| Modèle des documents exportés | Hibou, Classique, Moderne, Sobre, ou le tien : `modele.docx` et `modele.pptx` dans `modeles/entreprise/` |

Les composants : chat, documentation, supervision, notifications, tests (CI), relecture, évaluation, résumé de la semaine, page d’accueil, sauvegarde.

Un composant reste décoché au départ : **partage**, qui copie la documentation sur un partage Windows. Le compte est `lecture`, son mot de passe est dans `/root/hibou-acces.txt` sur forge. Le partage est chiffré (SMB3) et réservé aux réseaux privés.

## Personnes et secrets

| Question | Réponse conseillée |
| --- | --- |
| Administrateur, personnes | dans l’ordre de priorité ; la liste peut rester vide, tu les ajouteras ensuite (chapitre 11) |
| Phrase de passe | longue, notée hors ligne à deux endroits |

# Annexe C. Active Directory

*Pour l’administrateur.* Les personnes se connectent avec leur compte de l’entreprise, et leurs équipes suivent les groupes de l’annuaire.

## Préparer l’annuaire

- **Trois groupes** : `Hibou-Doc` (chat et documentation), `Hibou-Dev` (agent et dépôts de code) et `Hibou-Admins` (rôle administrateur, avec ses limites). Les noms sont libres, et un groupe placé dans un autre compte aussi.
- **Un compte de liaison** en lecture seule, par exemple `svc-hibou`, dont le mot de passe n’expire pas.
- **Le certificat LDAPS** du contrôleur de domaine, avec son nom dans le champ **SAN** : modèles « Kerberos Authentication » ou « Domain Controller Authentication ». Un nom présent seulement dans le CN est refusé.
- **L’autorité racine**, exportée avec `certutil -ca.cert autorite.cer` et copiée sur l’hôte.

## Relier Hibou

**Sur l’hôte de forge :**

```bash
./hibou annuaire            # relier, ou changer les réglages
./hibou annuaire retirer    # couper la connexion par l’annuaire
```

Hibou demande le nom du contrôleur (celui du certificat), son adresse si forge ne la trouve pas, le port (636), la base de recherche, le compte de liaison, les groupes et le fichier de l’autorité. Il essaie la liaison depuis forge et ne garde rien si elle échoue.

Recopie ensuite `config.env`, `secrets.chiffre` et `SHA256SUMS` sur les autres copies du bundle.

## Ce qui se passe ensuite

Chacun se connecte avec son identifiant Windows (`sAMAccountName`) et son mot de passe. Toutes les 5 minutes :

| Dans l’annuaire | Dans Hibou |
| --- | --- |
| une personne entre dans un groupe | son compte, ses équipes et son instance de l’agent sont créés |
| elle sort des groupes, ou son compte est désactivé | son compte est désactivé |
| elle entre dans `Hibou-Admins`, ou en sort | elle reçoit ou perd le rôle administrateur |
| l’annuaire ne répond pas, ou un groupe d’équipe paraît vide | personne n’est retiré |

Quand une personne sort des groupes, l’annuaire refuse aussitôt toute nouvelle connexion. Au passage suivant, 5 minutes au plus, tout ce qui était déjà ouvert se ferme : session du chat, supervision, jetons et clés de la
forge, instance de l’agent et dépôt du poste. Mesuré : 79 secondes.

- Le groupe `Hibou-Admins` fait exception : même vide, il retire le rôle à ceux qui en sortent. Un rôle donné par `hibou comptes administrateur` reste.
- Les personnes ajoutées par `hibou comptes` et le compte administrateur de Hibou ne sont jamais retirés.
- Pour donner une priorité à une personne de l’annuaire, ajoute-la aussi avec `hibou comptes`.
- Le diagnostic vérifie la liaison et prévient 60 jours avant la fin de l’autorité.

# Annexe D. Sauvegarde hors cluster

*Pour l’administrateur.* Une copie chiffrée part chaque nuit vers un Proxmox Backup Server situé ailleurs. Elle permet de tout refaire si le cluster est perdu.

## Ce qui part, et comment

À 4 h 30, l’hôte de forge envoie la dernière copie de Forgejo, le chat (base, fichiers, index), le journal d’audit et la configuration du bundle. Quelques Go, dédupliqués d’une nuit à l’autre.

Tout est chiffré sur l’hôte avant l’envoi, puis relu et comparé. Le serveur de sauvegarde ne voit rien.

> **Attention.** Sans la clé, les sauvegardes sont illisibles. Elle est dans `secrets.chiffre`, sur le disque du bundle. Imprime-la aussi et garde-la au coffre : `proxmox-backup-client key paperkey /etc/hibou/hors-cluster.cle`.

## Préparer le serveur de sauvegarde

**Sur le Proxmox Backup Server, une seule fois :**

```bash
proxmox-backup-manager datastore create hibou /chemin/du/datastore
proxmox-backup-manager user create hibou@pbs
proxmox-backup-manager user generate-token hibou@pbs sauvegarde
proxmox-backup-manager acl update /datastore/hibou DatastoreBackup --auth-id hibou@pbs
proxmox-backup-manager acl update /datastore/hibou DatastoreBackup --auth-id 'hibou@pbs!sauvegarde'
proxmox-backup-manager prune-job create hibou-elagage --store hibou --schedule daily --keep-daily 14 --keep-weekly 8 --keep-monthly 12
proxmox-backup-manager verify-job create hibou-verif --store hibou --schedule 'sat 06:00' --ignore-verified true --outdated-after 30
```

Note le secret affiché par la troisième commande. Avec le seul rôle **DatastoreBackup**, Hibou peut envoyer, jamais effacer. L’élagage et la vérification se font sur ce serveur.

## Activer les envois

**Sur l’hôte de forge :**

```bash
./hibou hors-cluster
./hibou hors-cluster retirer    # arrête les envois, garde la clé
```

Hibou demande l’adresse, le datastore, le jeton, le secret, et te fait confirmer l’empreinte.

Le secret peut aussi venir d’un fichier : `HIBOU_PBS_SECRET_FICHIER=…`. Une alerte part au-delà de 26 heures sans copie réussie.

Le troisième dimanche du mois à 5 h, Hibou rapatrie la dernière copie et la contrôle comme pour une vraie reprise, sans rien installer. Il lui faut dans `/var/lib` trois fois la taille de la copie, plus 2 Go. Pour le lancer tout de suite : `./hibou essai-reprise`.

## Reconstruire forge

Le cluster ou son stockage est perdu. Prends un hôte Proxmox neuf ou réparé, et un bundle de la **même version**.

1. Si le bundle n’a jamais reçu les réglages du serveur de sauvegarde, donne-les, avec la clé gardée au coffre :

    ```bash
    HIBOU_PBS_CLE_FICHIER=<clé sauvegardée> ./hibou hors-cluster
    ```

2. Lance la reconstruction, choisis la copie, puis tape « reconstruire ». Compte 30 à 45 minutes.

    ```bash
    ./hibou reconstruire
    ```

3. Si doc et dev sont perdues aussi, réinstalle-les sur leurs hôtes avec `./hibou installer doc` et `./hibou installer dev`.

Hibou remet la configuration du bundle, installe forge, puis y reprend les dépôts, les pièces jointes, les paquets et le chat. L’ancienne configuration est gardée en `*.avant-reconstruction`.

## Récupérer un fichier à la main

**Sur toute machine qui a `proxmox-backup-client` et la clé :**

```bash
export PBS_REPOSITORY='hibou@pbs!sauvegarde@<pbs>:hibou'
proxmox-backup-client snapshot list
proxmox-backup-client restore host/hibou-forge/<date> hibou.pxar /tmp/recup --keyfile <clé>
```

| Dans `/tmp/recup` | Contient |
| --- | --- |
| `bundle` | `config.env` et `secrets.chiffre` : avec un bundle de la même version, `installer forge` refait forge |
| `forgejo/forgejo-<date>.zip` | les dépôts (chapitre 15, « Récupérer un seul dépôt ») |
| `chat` | la base et les fichiers du chat |

# Annexe E. Plusieurs hôtes et cluster

*Pour l’administrateur.* Redémarrer forge ailleurs si son hôte tombe, partager un seul bundle, ne transporter que la différence.

## Redémarrer forge sur un autre nœud

Sur un cluster, forge peut repartir seule en 2 à 3 minutes, sans rien perdre. Hibou active cette haute disponibilité dès que c’est possible, à l’installation et à chaque mise à jour.

| Il faut | Pourquoi |
| --- | --- |
| 3 votes au moins (3 nœuds, ou 2 et un QDevice), avec quorum | un nœud seul ne doit jamais se croire majoritaire |
| les disques de forge sur un stockage partagé : NFS, Ceph… | l’autre nœud doit voir le même disque |
| aucune carte ni clé USB passée à forge | elle ne suivrait pas ; doc et dev restent donc en dehors |

**Sur l’hôte de forge :**

```bash
./hibou haute-disponibilite           # active, ou dit ce qui manque
./hibou haute-disponibilite retirer   # désactive et garde ce choix
```

- forge ne va jamais sur les hôtes de doc et dev, dont la mémoire est prise. Elle est relancée 2 fois, puis déplacée 2 fois au plus.
- La sauvegarde de nuit suit forge. Si le SSH root du cluster est fermé, lance `./hibou installer noeud` sur chaque nœud.
- Le processeur de la VM devient `x86-64-v2-AES`, commun à toutes les générations, au redémarrage suivant de forge.

Pour arrêter un nœud proprement, passe-le d’abord en maintenance : forge se déplace sans s’arrêter.

```bash
ha-manager crm-command node-maintenance enable <nœud>
```

## Partager un seul bundle

Plutôt que de déplacer le disque, un hôte partage le bundle aux autres en NFS, en lecture seule et sur le seul réseau d’administration. Choisis de préférence l’hôte de forge.

**Sur l’hôte qui partage :**

```bash
./hibou partage exporter /chemin/du/bundle   # une fois
./hibou partage publier /chemin/du/nouveau   # à chaque nouvelle version
./hibou partage etat
```

Le partage devient un stockage du cluster, `hibou-bundle`. Les commandes de Hibou le trouvent seules sur tous les nœuds.

| Où | Bundle à utiliser |
| --- | --- |
| hôte qui partage | `/srv/hibou-partage/actuel` : comptes, secrets et réglages s’y enregistrent |
| autres hôtes | `/mnt/pve/hibou-bundle/actuel`, en lecture seule |

Chaque version est copiée à côté de la précédente et vérifiée, puis elle prend sa place d’un coup. Les comptes et les réglages faits depuis sont repris, et les deux dernières versions sont gardées. Pour revenir à la précédente, dans le dossier partagé : `ln -sfn versions/<précédente> actuel`.

`./hibou mettre-a-jour tout /media/disque/hibou-bundle` fait tout en une fois : il publie le bundle du disque sur le partage, puis met à jour depuis le partage. Le disque peut ensuite être débranché.

Tu as déjà un stockage partagé ? `./hibou partager-bundle <dossier>` y copie le bundle.

## Ne transporter que la différence

Garde sur la machine connectée le fichier `SHA256SUMS` du bundle déjà installé.

**Sur la machine connectée :**

```bash
./hibou differentiel /mnt/hibou/bundle ancien-SHA256SUMS /mnt/transport/diff
```

**Côté isolé :**

```bash
./hibou appliquer /mnt/transport/diff /chemin/du/bundle
```

Le bundle complet est vérifié à la fin.

## Mettre les paquets sur un second disque

`./hibou disque-paquets <stockage> [Go]`, sur l’hôte de forge, déplace les paquets du miroir et les copies de forge sur un second disque.

# Annexe F. Actions de Hibou · Infra

*Pour l’administrateur.* La liste des changements possibles, les règles d’autonomie, et comment ajouter une action ou une sorte d’équipement.

## Changements possibles sur un commutateur

Syntaxe IOS : Cisco, Aruba-CX, ProCurve, Dell…

| Action | Effet | Risque |
| --- | --- | --- |
| `vlan-ajouter` | crée un VLAN nommé (2 à 4094) | faible |
| `port-description` | change la description d’un port | faible |
| `port-acces-vlan` | met un port en accès sur un VLAN | moyen |
| `port-trunk-vlan` | laisse passer un VLAN de plus sur un lien entre switchs déjà en trunk | moyen |
| `port-activer` | `no shutdown` | moyen |
| `port-desactiver` | `shutdown` | élevé |

## Régler l’autonomie par équipement

Le fichier `autonomie.json` du dépôt `hibou-nuit` dit, pour chaque action et chaque équipement (`*` pour tous), si Hibou applique seul (`"mode": "seul"`) ou attend (`"attendre"`).

- La règle la plus précise gagne ; à égalité, « attendre ».
- Une action à risque élevé n’est appliquée seule que par une règle qui la nomme.
- Avant chaque changement, la configuration de l’équipement est gardée.

Change ce fichier par pull request, ou règle les cas généraux dans l’onglet Infra.

**Ou sur l’hôte de forge :**

```bash
./hibou nuit autonomie port-activer=seul,vlan-ajouter=attendre
```

## Comment un changement est préparé

Le modèle écrit un court script qui tourne dans un bac à sable : sans réseau, sans identifiant, 3 minutes et 40 lectures au plus. Un courtier détient le compte de lecture, refuse toute commande d’écriture et note tout. Le script ne change rien : il choisit une action de la liste et ses paramètres. C’est Hibou qui calcule la différence, les lignes à envoyer et le retour arrière.

Sur Proxmox, Hibou · Infra a un accès en lecture seule (rôle `PVEAuditor`). Relancer une sauvegarde passe par un accès à part (rôle `HibouNuitSauvegarde`).

## Ajouter une action

S’il lui manque une action, Hibou la décrit et ouvre une pull request dans `hibou-nuit` (`actions/<nom>.json`). Relis-la une fois ; à la fusion, elle rejoint la liste.

Hibou cherche chaque appel dans ta documentation et cite la page. « Appel non trouvé dans la documentation » : vérifie-le dans le manuel de l’équipement avant de fusionner, il n’existe peut-être pas.

Une action ne contient jamais de code. Les lignes qui effacent, redémarrent ou touchent aux comptes et aux accès sont refusées : `reload`, `erase`, `username`, `aaa`, `line vty`…

## Ajouter une sorte d’équipement

Devant un équipement inconnu, Hibou décrit de la même façon une **famille** (`familles/<nom>.json`) d’après sa documentation. Exemple pour un contrôle d’accès lu par API :

```json
{"libelle": "ClearPass", "type": "api", "lecture": "/api/endpoint?limit=25", "equipements": ["nac1"]}
```

Et l’action qui va avec :

```json
{"libelle": "Changer le statut d’un poste", "famille": "clearpass", "risque": "moyen",
 "parametres": {"mac": "[0-9a-f]{12}", "statut": "Known|Unknown|Disabled"},
 "etat": "/api/endpoint/mac-address/{mac}", "avant": {"ancien": "status"}, "attendu": {"status": "{statut}"},
 "lignes": ["PATCH /api/endpoint/mac-address/{mac} {\"status\": \"{statut}\"}"],
 "retour": ["PATCH /api/endpoint/mac-address/{mac} {\"status\": \"{ancien}\"}"]}
```

L’accès de lecture se donne avec `./hibou nuit ajouter`, l’accès d’écriture à part avec `./hibou nuit ecriture nac1` : un en-tête (`Bearer …`, `Basic …`) ou `oauth2:/api/oauth:identifiant:secret`. Sans accès d’écriture, Hibou prépare et n’applique pas.

> **Conseil.** Essaie toujours une nouvelle famille sur un équipement ou un poste de test.

# Annexe G. Toutes les commandes

*Pour l’administrateur.* Rangées par ce que tu veux faire. `./hibou`, sans rien d’autre, ouvre un menu avec ce qui est possible sur la machine où tu es.

Rôles : `forge`, `doc`, `dev`, `noeud`. « Hôte » désigne l’hôte Proxmox de la VM concernée.

## Préparer et installer

| Commande | Où | Effet |
| --- | --- | --- |
| `telecharger [dossier]` | machine connectée | pose les questions et prépare le bundle |
| `verifier [dossier]` | partout | relit toutes les empreintes ; une mise à jour ne relit que les fichiers changés, et tout une fois par semaine |
| `differentiel <nouveau> <SHA256SUMS> <sortie>` | machine connectée | ne garde que ce qui a changé |
| `appliquer <différentiel> <bundle>` | côté isolé | applique un différentiel, puis vérifie tout |
| `en-ligne [dossier]` | hôte connecté | prépare le bundle dans une VM temporaire, puis installe |
| `installer <rôle>` | hôte | crée la VM et installe tout |
| `composants [liste]` | hôte de forge | change les composants installés |
| `partage exporter\|publier\|etat` | hôte qui partage | bundle partagé en NFS |
| `partager-bundle <dossier>` | hôte | bundle copié sur un stockage partagé existant |
| `disque-paquets <stockage> [Go]` | hôte de forge | paquets et copies sur un second disque |
| `autotest` | partout | cohérence des réglages |

## Contrôler et mesurer

| Commande | Où | Effet |
| --- | --- | --- |
| `diagnostic [--panne]` | hôte | contrôle tout ; `--panne` écrit un rapport à envoyer |
| `essai` | hôte de forge | parcours complet avec un compte temporaire |
| `banc [étapes]`, `banc declarer <domaine>` | hôte d’un banc d’essai | mise à jour, essais, captures, retour arrière, compte rendu |
| `evaluer <doc\|dev\|tout>` | forge | note les modèles |
| `evaluer agents` | forge | compare Hibou · Code avec et sans sous-agents, sur cinq petits projets |
| `bench [--oui]` | hôte de forge | mesure la vitesse ; `--oui` en heures ouvrées |
| `semaine [--afficher]` | forge | résumé de la semaine |
| `bilan [AAAA-MM] [--afficher]` | forge | bilan du mois en une page |
| `audit [jours] [personne]` | hôte ou forge | journal d’audit |
| `conformite [--pdf]` | hôte | dossier NIS2, ANSSI, RGPD, règlement sur l’IA |

## Gérer les personnes

| Commande | Où | Effet |
| --- | --- | --- |
| `comptes [action]` | hôte | `lister`, `ajouter`, `equipes`, `priorite`, `nouvelle-cle`, `administrateur`, `depart`, `confier`, `retirer`, `effacer` |
| `conservation [<mois>\|jamais]` | hôte | durée de vie des conversations |
| `annuaire [retirer]` | hôte de forge | Active Directory |
| `admin-web activer\|desactiver` | hôte de forge, et hôtes de doc et dev | page d’administration |
| `maintenance [annoncer [message]\|retirer]` | hôte ou forge | bandeau et notification |

## Mettre à jour et revenir en arrière

| Commande | Où | Effet |
| --- | --- | --- |
| `mettre-a-jour <rôle\|tout> [bundle]` | hôte | instantané, mise à jour, contrôle ; avec un bundle, le publie d’abord sur le partage |
| `revenir <forge\|doc\|dev>` | hôte | état d’avant la dernière mise à jour |
| `revenir-modeles <doc\|dev>` | hôte | modèles d’avant le dernier changement |
| `comparer-modeles <doc\|dev\|images> [--oui]` | hôte | essaie le candidat, l’adopte s’il ne perd rien |
| `comparer-modeles-annuler <doc\|dev\|images>` | hôte | remet le modèle d’avant |

## Sauvegarder et protéger

| Commande | Où | Effet |
| --- | --- | --- |
| `sauvegarder` | hôte de forge | sauvegarde forge tout de suite |
| `restaurer [forge]` | hôte de forge | remet une sauvegarde de nuit |
| `essai-restauration` | hôte de forge | essaie la dernière sauvegarde |
| `fiche-secours` | hôte | deux pages à imprimer pour le jour où tout est arrêté |
| `hors-cluster [retirer]` | hôte de forge | copie chiffrée hors du cluster |
| `essai-reprise` | hôte de forge | essaie la dernière copie hors cluster |
| `reconstruire` | hôte | refait forge depuis la copie hors cluster |
| `haute-disponibilite [retirer]` | hôte de forge | redémarrage sur un autre nœud |
| `renouveler-secrets [auto <jours\|non>]` | hôte de forge | nouveaux secrets, tout de suite ou régulièrement |

## Hibou · Infra

Toutes commencent par `hibou nuit` et se lancent sur l’hôte de forge.

| Commande | Effet |
| --- | --- |
| `activer`, `essai` | mettre en service, faire une passe maintenant |
| `ajouter` | déclarer un équipement : nom, accès SSH, SNMP ou API, adresse, compte, commandes |
| `plage <début-fin>` | horaire de nuit |
| `actions <liste\|aucune>` | réparations permises |
| `preparer oui`, `ecriture <équipement> [compte]` | préparation des changements, accès d’écriture |
| `appliquer <numéro>`, `refuser <numéro>`, `annuler <numéro>` | décider d’un changement, ou revenir en arrière |
| `autonomie <action>=seul\|attendre` | ce qu’il peut faire seul |
| `docs <dépôts\|aucun>` | documentation qu’il consulte |
| `balayage <plages\|aucun>` | plages où il cherche les appareils muets |
| `surveiller oui\|non` | appareils inconnus cherchés aussi en journée |
| `arreter`, `reprendre` | arrêt d’urgence ; aussi `hibou-nuit arreter` sur forge |
| `revoquer` | retirer tous ses accès |

## Réparer forge

| Commande, sur forge | Effet |
| --- | --- |
| `configurer` | rejoue comptes, dépôts et connexion unique |
| `certificats` | contrôle et répare les certificats, seule à chaque démarrage |
| `miroir` | republie le miroir dans HibouFactory |

## Réglages avancés

Dans `config.env`, appliqués à la mise à jour suivante :

| Réglage | Effet |
| --- | --- |
| `HIBOU_CLAVIER` | clavier des VM |
| `HIBOU_RESEAU` | réseau d’administration, le seul où le bundle est partagé |
| `HIBOU_RENFORT=0` | plus de demandes « Hibou » sur dev |
| `HIBOU_AUDIT_MOIS` | durée du journal d’audit, 12 mois au départ |
| `HIBOU_PARTAGE_RESEAUX` | réseaux qui voient le partage de la documentation |
| `HIBOU_CPU_TYPE_FORGE` | processeur de forge, commun à tous les nœuds |
| `HIBOU_HA_FORGE=non` | pas de haute disponibilité |
| `HIBOU_RAM_ESSAI` | mémoire de l’essai de restauration, en Mo |

Devant une commande, pour cette fois seulement :

| Réglage | Effet |
| --- | --- |
| `HIBOU_SAUTER=vm,copie` | saute des étapes de l’installation |
| `HIBOU_INSTANTANE=non` | met à jour sans instantané, donc sans filet |
| `HIBOU_RETOUR_AUTO=non` | garde la VM en l’état après un échec, pour chercher la cause |
| `HIBOU_MAINTENANCE=non` | met à jour sans prévenir l’équipe |
| `HIBOU_SAUVEGARDE=<volid>` | choisit la sauvegarde à restaurer |
| `HIBOU_SANS_SECURITE=1` | restaure sans sauvegarder l’état actuel |
| `HIBOU_PBS_SECRET_FICHIER`, `HIBOU_PBS_CLE_FICHIER` | secret et clé de la copie hors cluster, lus dans un fichier |

## Fichiers utiles

| Fichier | Où | Contenu |
| --- | --- | --- |
| `/root/hibou-acces.txt` | forge | adresses et clés, à remettre puis effacer |
| `/var/log/hibou/maj-<rôle>-<date>.txt` | hôte | compte rendu d’une mise à jour |
| `/var/log/hibou/secrets-<date>.txt` | hôte de forge | compte rendu d’un renouvellement des secrets |
| `/var/lib/hibou/essais-restauration.tsv` | hôte de forge | historique des essais de restauration |
| `/srv/hibou/audit` | forge | journal d’audit |
| `/srv/forgejo/data/sauvegardes` | forge | copies de Forgejo, 14 jours |
| `/srv/models.precedent` | doc et dev | modèles d’avant le dernier changement |
| `/srv/hibou/completion` | dev | modèle de complétion retenu, et les mesures |

## Noms des alertes

À écrire dans l’en-tête de la procédure qui y répond (chapitre 13).

| Sujet | Noms |
| --- | --- |
| Services | `ServiceArrete`, `ServicesPasSurveilles`, `ChatSansReponse`, `MachineInjoignable`, `ControleEnEchec`, `SupervisionEnErreur` |
| Sauvegarde de nuit | `SauvegardeEnRetard`, `SauvegardeJamaisReussie`, `HorsClusterEnEchec`, `HorsClusterJamaisReussie` |
| Essai de restauration | `EssaiRestaurationEnEchec`, `EssaiRestaurationAncien`, `EssaiRestaurationJamaisFait` |
| Essai de reprise | `EssaiRepriseEnEchec`, `EssaiRepriseAncien`, `EssaiRepriseJamaisFait` |
| Cartes et modèles | `ServeurModelesArrete`, `GpuTropChaud`, `AttenteLongue`, `FileBloquee`, `ContexteSature`, `ModelesEnRecul`, `ModeleModifie`, `EvaluationEnRecul`, `EvaluationAncienne` |
| Disques | `DisquePresquePlein`, `ErreurSmart` |
| Contenu et code | `ReponsesMalNotees`, `PagesARevoir`, `DocumentationNonPubliee`, `DependanceManquante`, `BaseFaillesAncienne` |
| Accès | `EchecsDeConnexion`, `AuditArrete`, `RetraitsEnMasse` |
