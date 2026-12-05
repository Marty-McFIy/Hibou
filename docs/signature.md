# Vérifier une version de Hibou

Depuis la 0.9.14, chaque archive publiée est signée, ainsi que son tag Git. L’empreinte `.sha256` seule ne protège pas
d’une archive remplacée avec son empreinte : la signature, si.

Clé de signature des versions (ed25519) :

```
SHA256:NVg8/8BINsa6DCaLsxJI/DDh6tvs65tefaj3Ba6x0qI hibou-releases
```

La clé publique est dans [signature/allowed_signers](signature/allowed_signers). Garde-en une copie à part (sur le
poste qui prépare le bundle) : une signature ne vaut que si la clé vient d’une source sûre, pas de la page qui sert
l’archive.

## Archive

Télécharge l’archive, sa signature `.sig` et `allowed_signers`, puis :

```bash
ssh-keygen -Y verify -f allowed_signers -I hibou-releases -n file \
  -s hibou-0.10.0.tar.gz.sig < hibou-0.10.0.tar.gz
```

Réponse attendue : `Good "file" signature for hibou-releases with ED25519 key SHA256:NVg8/8BI…`.
Tout autre message : n’utilise pas l’archive.

## Tag Git

```bash
git config gpg.ssh.allowedSignersFile docs/signature/allowed_signers
git tag -v v0.10.0
```

Seul `ssh-keygen` (OpenSSH 8.1 ou plus récent) est nécessaire, sans accès réseau.
