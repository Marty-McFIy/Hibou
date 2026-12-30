---
name: publier
description: Publier une version de Hibou, de la fusion dans main à la page de version. À utiliser seulement pour une version autorisée par le propriétaire et essayée en entier.
---
Machine qui a les clés de signature seulement. Jamais de clé dans GitHub, un journal ou un compte rendu.

## 1. Conditions, à vérifier une par une

- Accord écrit du propriétaire pour cette version. Un défaut bloquant ou un doute de sécurité ouvert : arrête-toi et demande.
- `hibou essai` et `hibou diagnostic` réussis au banc sur le commit à publier, CI verte sur ce commit.
- `VERSION_HIBOU` et `docs/images/badge-version.svg` (même numéro, `liens.py` le contrôle), `CHANGELOG.md` (date),
  `docs/notes-de-version/v<V>.md`, journal, captures changées et PDF du manuel à jour (`docs/manuel/captures-admin.py`, puis `docs/manuel/construire-pdf.py`).
- `HANDOFF.md` nettoyé : il ne garde que ce qui reste à faire.
- Contrôles de `CLAUDE.md` réussis, contrôle anti-fuite compris.

## 2. Fusion et tag

`V`, `BRANCHE`, `CLE_ED` (ed25519) et `CLE_ML` (ML-DSA-87) sont à définir d’abord.

```bash
set -euo pipefail
git fetch origin main "$BRANCHE" && git switch main && git pull --ff-only
git merge --no-ff "origin/$BRANCHE" -m "Hibou $V"
git -c gpg.format=ssh -c user.signingkey="$CLE_ED.pub" tag -s "v$V" -m "Hibou $V"
git config gpg.ssh.allowedSignersFile docs/signature/allowed_signers && git tag -v "v$V"
```

## 3. Archive : signer, puis vérifier avant tout envoi

```bash
A="hibou-$V.tar.gz"
git archive --format=tar.gz --prefix="hibou-$V/" -o "$A" "v$V"
sha256sum "$A" > "$A.sha256"
ssh-keygen -Y sign -f "$CLE_ED" -n file "$A"
openssl pkeyutl -sign -rawin -inkey "$CLE_ML" -in "$A" -out "$A.sig.mldsa"
ssh-keygen -Y verify -f docs/signature/allowed_signers -I hibou-releases -n file -s "$A.sig" < "$A"
openssl pkeyutl -verify -rawin -pubin -inkey docs/signature/hibou-releases-mldsa87.pem -in "$A" -sigfile "$A.sig.mldsa"
```

## 4. Envoi

La nouvelle page d’abord, l’ancienne retirée ensuite : le site d’installation trouve toujours une version.

```bash
PRECEDENTE=$(gh api "repos/{owner}/{repo}/releases/latest" --jq .tag_name)
git push origin main "v$V"
gh release create "v$V" --title "Hibou $V" --notes-file "docs/notes-de-version/v$V.md" --verify-tag \
  "$A" "$A.sha256" "$A.sig" "$A.sig.mldsa" docs/Hibou-manuel.pdf
[ "$PRECEDENTE" = "v$V" ] || gh release delete "$PRECEDENTE" --yes   # son tag reste
```

## 5. Preuve

Retélécharge les fichiers de la page et refais les deux vérifications de signature. Contrôle la CI de `main`, le site et le badge de
version. Dis ce qui a été vérifié, avec les sorties ; préviens le propriétaire. Ferme ensuite les pull requests réunies dans cette version.
