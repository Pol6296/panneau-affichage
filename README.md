# Panneau d’affichage • 0.2.2-rc2

![Mini-PC piloté depuis un ordinateur portable et diffusant un tableau de supervision sur un écran mural](docs/images/panneau-affichage.png)

*Illustration générée pour le projet. Les interfaces et les données présentées sont fictives.*

## Mise à jour de l’application

La version candidate ajoute un canal de mise à jour applicative. L’ISO disponible reste celle de la version **0.1.0-rc3** et ne contient pas ce canal : après une installation neuve, suivez **une fois** l’[amorçage du tutoriel](TUTORIEL.md#5-installer-le-canal-de-mise-à-jour-après-une-installation-neuve). Les versions suivantes s’installent depuis **Dépannage → Mises à jour de l’application**. Consultez aussi le [guide technique des mises à jour](MISE-A-JOUR-APPLICATION.md).

![Démonstration fictive : rechercher et installer une mise à jour de l’application](docs/animations/maj.gif)

*Animation de démonstration avec des versions et des états fictifs. D’autres animations montrent [l’import et la rotation](TUTORIEL.md#6-se-connecter-et-afficher-un-contenu) et le [planning](TUTORIEL.md#programmer-les-horaires-de-lécran).*

## Télécharger et installer

[Télécharger la version 0.1.0-rc3 sur GitHub](https://github.com/Pol6296/panneau-affichage/releases/tag/v0.1.0-rc3) · [Tutoriel de A à Z : téléchargement, installation et première utilisation](TUTORIEL.md)

## Installation rapide

> [!IMPORTANT]
> La version 0.1.0-rc3 est réservée aux essais internes. Commencez par une machine virtuelle isolée. L’installation sur clé USB et mini-PC physique reste à valider.

```mermaid
flowchart LR
    A["Image ISO vérifiée"] --> B{"Support de démarrage"}
    B -->|Machine virtuelle| C["Lecteur virtuel"]
    B -->|Mini-PC de test| D["Clé USB"]
    C --> E["Assistant local"]
    D --> E
    E --> F["Disque interne"]
    F --> G["Panneau prêt"]
```

### 1. Préparer le support

Sur la [page de la version](https://github.com/Pol6296/panneau-affichage/releases/tag/v0.1.0-rc3), téléchargez les deux parties de l’image (`.iso.001` et `.iso.002`) et le fichier `.sha256`. Assemblez les parties pour obtenir `panneau-0.1.0-rc3-amd64.iso` en suivant le [tutoriel de téléchargement](TUTORIEL.md#2-reconstituer-et-vérifier-limage). L’image n’est pas incluse dans le dépôt source. Pour la produire, suivez la [procédure de construction](#reconstruire-sans-le-boîtier).

Dans PowerShell, ouvrez le dossier de l’image et lancez la commande suivante.

```powershell
Get-FileHash .\panneau-0.1.0-rc3-amd64.iso -Algorithm SHA256
```

Comparez le résultat à l’empreinte fournie par l’équipe. **En cas de différence, arrêtez-vous.**

| Support | Préparation |
|---|---|
| **Machine virtuelle** · recommandé | Prévoyez 2 processeurs virtuels, 4 Gio de mémoire, un seul disque vierge de 32 Go et une carte réseau sur un réseau de test. Montez l’image dans le lecteur virtuel. |
| **Mini-PC de test** | Écrivez l’image en mode disque sur une clé USB de 8 Go ou plus. Cette opération efface la clé. Branchez l’écran, le clavier et le câble réseau. Débranchez les autres disques. |

### 2. Démarrer et répondre à l’assistant

Démarrez sur le support et choisissez **Panneau - Installation locale**. Appuyez sur **Entrée** pour accepter une valeur entre crochets.

| Question | Réponse conseillée pour le premier essai |
|---|---|
| Disque cible | Repérez le modèle, la capacité et le numéro de série si disponible. Saisissez le chemin complet proposé pour le disque vierge. |
| Nom, langue et fuseau | Par exemple `ecran-accueil`, `fr_FR` et `Europe/Paris`. |
| Interface et réseau | Sélectionnez la carte Ethernet reliée au réseau de gestion. Choisissez `dhcp` pour recevoir une adresse automatiquement. En mode `fixe`, renseignez l’adresse privée, le masque, la passerelle et les serveurs de noms. |
| Comptes Linux et web | Choisissez deux mots de passe différents, chacun de 14 caractères minimum, sans deux-points. Conservez-les dans votre coffre-fort. |
| Accès distant sécurisé (SSH) | Laissez `non` pour le premier essai. |

> [!WARNING]
> **La confirmation efface tout le disque sélectionné.** Vérifiez une dernière fois le modèle et la capacité. Saisissez la formule exacte affichée par l’assistant uniquement si vous reconnaissez le disque. En cas de doute, appuyez sur **Entrée** sans rien saisir pour annuler.

### 3. Redémarrer sur le disque interne

À la demande **Please remove the live-medium**, retirez la clé ou déconnectez l’image du lecteur virtuel. Appuyez sur **Entrée** si nécessaire. Si le menu d’installation revient, sélectionnez le disque interne au démarrage.

L’écran doit afficher **Panneau prêt**. Relevez l’adresse complète, y compris le port `8443`.

<p align="center">
  <img src="accueil-uefi.png" width="510" alt="Premier démarrage en machine virtuelle. L’écran indique Panneau prêt et affiche l’adresse de gestion sous le titre.">
</p>

*Capture réelle du test. Utilisez l’adresse affichée sur votre propre écran.*

### 4. Afficher une première image

```mermaid
flowchart LR
    A["Poste de gestion"] -->|"Navigateur · connexion chiffrée"| B["Boîtier · port 8443"]
    B -->|"Câble HDMI"| C["Écran de diffusion"]
```

1. Depuis un ordinateur du même sous-réseau, ouvrez l’adresse affichée. [Vérifiez l’empreinte du certificat](ADMIN.md#exploitation-locale) avant de vous connecter avec le **compte web**.
2. Dans **Configurer le premier affichage**, choisissez **Image ou vidéo**. Si vous avez fermé l’assistant, ouvrez **Diffusion**.
3. Sélectionnez une image JPG ou PNG, puis cliquez sur **Importer**.
4. Choisissez **Un seul contenu**, sélectionnez l’image et cliquez sur **Appliquer sur l’écran**.

**Résultat attendu** — Votre image remplace l’écran d’accueil sur le moniteur connecté au boîtier.

<details>
<summary>Pas d’adresse ou page de gestion inaccessible ?</summary>

- Vérifiez le câble ou la carte virtuelle et l’attribution d’une adresse privée.
- Vérifiez que le poste de gestion est sur le même sous-réseau et que l’adresse commence par `https://` et se termine par `:8443`.
- Si l’empreinte du certificat diffère, interrompez la connexion et contactez le technicien. N’exposez jamais le port de gestion sur Internet.

</details>

[Guide d’installation détaillé](CLIENT.md) · [Administration et maintenance](ADMIN.md) · [Tests et limites de la version](TESTS.md)

---

## Reconstruire sans le boîtier

Utiliser une machine virtuelle (VM) Debian 13 amd64 dédiée avec 4 cœurs, 8 Gio de mémoire et 30 Gio disponibles. Installer les outils ci-dessous dans cette VM. Vérifier la provenance du dépôt et les empreintes des fichiers avant utilisation.

```sh
sudo apt-get update
sudo apt-get install --no-install-recommends xorriso python3 curl ca-certificates
python3 -B test_install.py
python3 -B test_pack.py
bash build.sh
sha256sum -c panneau-0.2.0-rc1-amd64.iso.sha256
```

Lancer la construction sans privilège dans une copie propre. Le premier passage télécharge l’image Debian Live standard 13.8.0 et les archives de packages.lock.json. Pour reconstruire hors ligne, archiver le fichier debian-live-13.8.0-amd64-standard.iso et le répertoire debs depuis la première construction. Les miroirs publics font tourner les versions. Un cache interne immuable et les sources correspondantes sont indispensables à une conservation durable. En cas de paquet absent, restaurer le cache ou requalifier un nouveau verrou. Ne pas désactiver les contrôles.

Les scripts reproduisent le contenu visé. Les dates, identifiants de volume et métadonnées de fabrication peuvent changer l’empreinte binaire. Les empreintes détectent un fichier altéré uniquement si la référence est fiable. Aucun secret de signature ne doit être commité. Le dépôt ne contient pas les binaires Debian.

## Arborescence

- VERSION identifie la version de l’application et de l’installateur.
- base.packages liste les paquets de la base. packages est la sélection fonctionnelle. packages.lock.json donne les versions, chemins Debian et empreintes des compléments.
- root contient exclusivement les fichiers applicatifs génériques à déployer. payload.list fixe la liste des fichiers admis. Toute modification de cette liste doit être revue. pack.py contrôle la syntaxe et recherche les marqueurs connus. files.tar est généré localement.
- assemble.sh rejoue les informations d’amorçage hybrides de Debian avec xorriso et ajoute les menus, le point d’entrée hook et le répertoire panel.
- install.py prépare un disque vierge et exécute panneau-initialize dans le nouveau système. Le système installé n’utilise pas le disque de la VM de construction.
- CLIENT.md, ADMIN.md, ARCHITECTURE.md et TESTS.md délimitent les procédures et les fonctions qualifiées.

## Préparer une autre marque

Modifier root/etc/panneau/brand.json et remplacer root/opt/panneau/static/logo.svg par un logo local autorisé, sans code actif ni ressource distante. Employer une couleur sombre avec un contraste suffisant sur blanc. Le nom, le logo et l’accent principal se configurent avant la construction. Les nuances secondaires restent celles du thème de base. Tester les deux thèmes et la connexion sur mobile. Aucun droit de marque n’est inclus.

## Processus de publication proposé

Pour chaque version, créer une branche dédiée, épingler une image Debian et des index dont les signatures ont été vérifiées, actualiser la liste de paquets, produire les sources correspondantes et le manifeste de licences puis lancer les tests. Après acceptation seulement, taguer la version, signer le manifeste avec une clé hors ligne, publier image, signatures, sources et notes de version. Réserver les versions candidates au laboratoire. La publication continue et la distribution signée restent à raccorder à l’infrastructure de l’éditeur.

## Contrôles supplémentaires

Dans la machine de construction, lancer `python3 verify_iso.py panneau-0.2.0-rc1-amd64.iso` avec xorriso. Conserver les assertions Python actives. Comparer les 147 paquets au verrou et les fichiers à la source. Pour la qualification sur une machine installée, copier séparément les deux outils ci-dessous et les lancer comme utilisateur ordinaire dans un répertoire vide.

- `python3 diagnostic.py > diagnostic.json` relève les versions et états de services sans joindre les journaux. Relire le fichier avant de le transmettre.
- `python3 audit_paquets.py` produit le fichier paquets-installation.csv pour la revue des licences. La détection des mentions ne remplace pas la lecture des notices.

## Canal applicatif en atelier

L’outil release.py appartient au dépôt. Il n’est ni installé dans l’image ni accessible au navigateur. Il prépare et vérifie un manifeste Ed25519 pour un lot applicatif sur une station de confiance. Il ne valide pas le contenu métier de l’archive, ne l’extrait pas et ne modifie aucun boîtier. Le canal applicatif et sa procédure d’amorçage sont décrits dans [le guide des mises à jour](MISE-A-JOUR-APPLICATION.md). Debian conserve son propre canal de mise à jour.

Utiliser Python 3.11 ou supérieur avec le module cryptography, fourni sur Debian 13 par python3-cryptography. Tester d’abord avec `python3 -B test_release.py`. Obtenir une paire Ed25519 au format PEM par la procédure de gestion des clés de l’éditeur. Conserver la clé privée chiffrée hors ligne. Distribuer la clé publique par un canal indépendant. Aucun fichier de clé ne doit entrer dans le dépôt ou le lot. Garder la copie à signer en lecture seule et vérifier sa provenance.

Exemple de commande dans le répertoire du projet. Le dossier lot contient uniquement application.tar avant signature. Le nombre 21 est un compteur strictement croissant, 10 le compteur minimal compatible et 20 celui du système de test.

```sh
python3 release.py lot /media/coffre/signature.pem sign 1.1.0 21 10 notes.txt
python3 release.py lot /etc/atelier/verification.pem verify 20
```

La commande de signature interroge le terminal pour déchiffrer la clé. La vérification renvoie le manifeste si la signature, la plateforme, la validité, le compteur, la taille et l’empreinte concordent. Les nouveaux manifestes n’expirent pas automatiquement ; les anciens conservent leur date d’expiration. Un code de sortie non nul bloque la suite. Une horloge fiable et une gestion de clé protégée restent nécessaires. Le service conserve son état et reprend une transaction interrompue ; voir le guide des mises à jour pour les limites et la reprise.

Pour vérifier le service web sans se connecter, relever sur la console locale l’empreinte SHA-256 du certificat avec `openssl x509 -in /etc/panneau/tls.crt -noout -fingerprint -sha256`. Depuis le réseau de gestion, lancer `python3 test_https.py ADRESSE EMPREINTE` en remplaçant les paramètres par l’adresse privée et la valeur hexadécimale après le signe égal. L’option `--forward PORT` vise le port local redirigé vers la machine virtuelle. L’outil compare le certificat, vérifie le formulaire et les en-têtes puis contrôle les refus d’accès à l’état, à l’accueil interne et à la console distante. Une empreinte obtenue depuis la seule connexion examinée mesure la stabilité du certificat et ne prouve pas l’identité de l’équipement.
