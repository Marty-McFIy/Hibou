# Vérifier une version de Hibou

Depuis la 0.9.14, chaque archive publiée est signée, ainsi que son tag Git. L’empreinte `.sha256` seule ne protège pas
d’une archive remplacée avec son empreinte : la signature, si.

Depuis la 0.12.0, chaque archive porte **deux signatures** indépendantes (hybride, comme le recommande l’ANSSI) :
ed25519 (`.sig`) et **ML-DSA-87** (`.sig.mldsa`, FIPS 204, résistante à un ordinateur quantique). Vérifie les deux.

Clé de signature des versions (ed25519) :

```
SHA256:NVg8/8BINsa6DCaLsxJI/DDh6tvs65tefaj3Ba6x0qI hibou-releases
```

La clé publique est dans [signature/allowed_signers](signature/allowed_signers). Garde-en une copie à part (sur le
poste qui prépare le bundle) : une signature ne vaut que si la clé vient d’une source sûre, pas de la page qui sert
l’archive.

Clé de signature post-quantique (ML-DSA-87), empreinte SHA-256 de la clé publique (format DER) :

```
f366ccbf54a2cce1eb39a7e66eac3ebac44954e8a65e5f04712318999bb9d85a
```

Clé publique : [signature/hibou-releases-mldsa87.pem](signature/hibou-releases-mldsa87.pem).

## Archive

Télécharge l’archive, sa signature `.sig` et `allowed_signers`, puis :

```bash
ssh-keygen -Y verify -f allowed_signers -I hibou-releases -n file \
  -s hibou-<version>.tar.gz.sig < hibou-<version>.tar.gz
```

Réponse attendue : `Good "file" signature for hibou-releases with ED25519 key SHA256:NVg8/8BI…`.

Puis la signature post-quantique, avec OpenSSL 3.5 ou plus récent (Ubuntu 26.04, Debian 13) :

```bash
openssl pkey -pubin -in hibou-releases-mldsa87.pem -outform DER | sha256sum   # doit donner f366ccbf…bb9d85a
openssl pkeyutl -verify -rawin -pubin -inkey hibou-releases-mldsa87.pem \
  -in hibou-<version>.tar.gz -sigfile hibou-<version>.tar.gz.sig.mldsa
```

Réponse attendue : `Signature Verified Successfully`. Tout autre message, pour l’une ou l’autre signature :
n’utilise pas l’archive.

## Tag Git

```bash
git config gpg.ssh.allowedSignersFile docs/signature/allowed_signers
git tag -v v<version>
```

Seuls `ssh-keygen` (OpenSSH 8.1 ou plus récent) et `openssl` (3.5 ou plus récent) sont nécessaires, sans accès réseau.
Les tags Git restent signés en ed25519 seul : Git ne sait pas encore signer en ML-DSA.
