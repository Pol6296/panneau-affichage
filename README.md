# Panneau d’affichage • 0.1.0-rc2

**Lot de qualification interne pour machine virtuelle.** Aucun usage client avant validation de TESTS.md. Installation destructive après confirmation. Ne jamais présenter un disque de production à l’installateur. Cette image ne constitue pas un effacement sécurisé des données antérieures.

## Reconstruire sans le boîtier

Utiliser une machine virtuelle (VM) Debian 13 amd64 dédiée avec 4 cœurs, 8 Gio de mémoire et 30 Gio disponibles. Installer les outils ci-dessous dans cette VM. Vérifier la provenance du dépôt et les empreintes des fichiers avant utilisation.

```sh
sudo apt-get update
sudo apt-get install --no-install-recommends xorriso python3 curl ca-certificates
python3 -B test_install.py
bash build.sh
sha256sum -c panneau-0.1.0-rc2-amd64.iso.sha256
```

Lancer la construction sans privilège dans une copie propre. Le premier passage télécharge l’image Debian Live standard 13.8.0 et les archives de packages.lock.json. Pour reconstruire hors ligne, archiver le fichier debian-live-13.8.0-amd64-standard.iso et le répertoire debs depuis la première construction. Les miroirs publics font tourner les versions. Un cache interne immuable et les sources correspondantes sont indispensables à une conservation durable. En cas de paquet absent, restaurer le cache ou requalifier un nouveau verrou. Ne pas désactiver les contrôles.

Les scripts reproduisent le contenu visé. Les dates, identifiants de volume et métadonnées de fabrication peuvent changer l’empreinte binaire. Les empreintes détectent un fichier altéré uniquement si la référence est fiable. Aucun secret de signature ne doit être commité. Le dépôt ne contient pas les binaires Debian.

## Arborescence

- VERSION identifie la version de l’application et de l’installateur.
- base.packages liste les paquets de la base. packages est la sélection fonctionnelle. packages.lock.json donne les versions, chemins Debian et empreintes des compléments.
- root contient exclusivement les fichiers applicatifs génériques à déployer. pack.py contrôle la syntaxe et recherche les marqueurs connus. files.tar est généré localement.
- assemble.sh rejoue les informations d’amorçage hybrides de Debian avec xorriso et ajoute les menus, le point d’entrée hook et le répertoire panel.
- install.py prépare un disque vierge et exécute panneau-initialize dans le nouveau système. Le système installé n’utilise pas le disque de la VM de construction.
- CLIENT.md, ADMIN.md, ARCHITECTURE.md et TESTS.md délimitent les procédures et les fonctions qualifiées.

## Préparer une autre marque

Modifier root/etc/panneau/brand.json et remplacer root/opt/panneau/static/logo.svg par un logo local autorisé, sans code actif ni ressource distante. Employer une couleur sombre avec un contraste suffisant sur blanc. Le nom, le logo et l’accent principal se configurent avant la construction. Les nuances secondaires restent celles du thème de base. Tester les deux thèmes et la connexion sur mobile. Aucun droit de marque n’est inclus.

## Processus de publication proposé

Pour chaque version, créer une branche dédiée, épingler une image Debian et des index dont les signatures ont été vérifiées, actualiser la liste de paquets, produire les sources correspondantes et le manifeste de licences puis lancer les tests. Après acceptation seulement, taguer la version, signer le manifeste avec une clé hors ligne, publier image, signatures, sources et notes de version. Réserver les versions candidates au laboratoire. La publication continue et la distribution signée restent à raccorder à l’infrastructure de l’éditeur.
