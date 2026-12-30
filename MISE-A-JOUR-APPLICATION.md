# Mises à jour de l’application

Le canal applicatif est distinct des mises à jour Debian. Dans **Dépannage → Mises à jour de l’application**, cliquez sur **Rechercher une version**, consultez les notes puis confirmez **Installer la version**. Le boîtier doit accéder à GitHub en HTTPS et disposer d’une horloge correcte. Le panneau vérifie la signature, l’intégrité, la compatibilité et le numéro de séquence avant installation. La diffusion peut être interrompue ; ne coupez pas l’alimentation. La récupération au démarrage restaure la version précédente si l’installation a été interrompue avant sa validation. Une sauvegarde de la machine reste nécessaire avant intervention.

La recherche comprend les versions candidates publiées. Elle examine les 30 publications les plus récentes et ignore celles sans lot applicatif. Une version candidate est destinée aux essais internes. Les données, comptes, certificats, réseau, profils, contenus et logo local sont conservés. Le modèle HTML est reconstruit avec la marque, le nom et le fuseau configurés ; les modifications manuelles libres du HTML ne sont pas fusionnées. Le moteur de mise à jour lui-même est figé dans ce format : une modification de ce moteur exige une migration distincte. Les services et configurations système ne sont pas inclus dans le lot applicatif.

## Équiper une installation 0.1.0-rc3 existante

La première installation du canal est une intervention locale d’administration. Elle est réservée à une installation Debian 13 amd64 **0.1.0-rc3 reconnue**, dont les fichiers applicatifs, le service web et l’interface correspondent à la version de référence. Une machine plus ancienne ou une interface modifiée librement est refusée : ne forcez pas la procédure. Avant l’intervention, sauvegardez et vérifiez la restauration conformément à [ADMIN.md](ADMIN.md#sauvegarde-avant-toute-intervention).

Téléchargez depuis la [version 0.2.0-rc1](https://github.com/Pol6296/panneau-affichage/releases/tag/v0.2.0-rc1) les fichiers `bootstrap-panneau-0.2.0-rc1.tar.gz`, `bootstrap-panneau-0.2.0-rc1.sig` et `trusted.pem`. Récupérez et confirmez l’empreinte de clé par un canal indépendant. Sur la console locale du panneau, placez les trois fichiers dans un répertoire réservé à root, puis vérifiez la clé et la signature **avant d’extraire ou d’exécuter quoi que ce soit** :

```sh
sudo -i
install -d -m 700 /var/lib/panneau-bootstrap-reception
cd /var/lib/panneau-bootstrap-reception
curl -fLO https://github.com/Pol6296/panneau-affichage/releases/download/v0.2.0-rc1/bootstrap-panneau-0.2.0-rc1.tar.gz
curl -fLO https://github.com/Pol6296/panneau-affichage/releases/download/v0.2.0-rc1/bootstrap-panneau-0.2.0-rc1.sig
curl -fLO https://github.com/Pol6296/panneau-affichage/releases/download/v0.2.0-rc1/trusted.pem
openssl pkey -pubin -in trusted.pem -outform DER | sha256sum
```

L’empreinte SHA-256 DER attendue pour cette clé est :

```text
35f0b08f3287a4e8e859dc93b512396aed6c5f54faa1b2e77d5d89008cae7e8e
```

Si elle correspond à la référence vérifiée indépendamment, poursuivez :

```sh
openssl pkeyutl -verify -pubin -inkey trusted.pem -rawin -in bootstrap-panneau-0.2.0-rc1.tar.gz -sigfile bootstrap-panneau-0.2.0-rc1.sig &&
  tar -xzf bootstrap-panneau-0.2.0-rc1.tar.gz &&
  python3 -I /var/lib/panneau-bootstrap-reception/bootstrap_app_update.py /var/lib/panneau-bootstrap-reception/lot /var/lib/panneau-bootstrap-reception/trusted.pem 35f0b08f3287a4e8e859dc93b512396aed6c5f54faa1b2e77d5d89008cae7e8e /var/lib/panneau-bootstrap-reception/old-template.html
```

La vérification OpenSSL doit indiquer `Signature Verified Successfully`. En cas de refus, arrêtez-vous et conservez le message. L’outil vérifie à nouveau la signature du lot, initialise le canal puis installe l’application sans repartitionner le disque. Ne supprimez pas l’état de mise à jour pour forcer un retour en arrière. Après installation, ouvrez Dépannage et vérifiez l’interface, le contenu affiché et les services. Le même amorçage peut être relancé après une interruption si son plan et ses fichiers correspondent.

Les images construites à partir du code de cette version intègrent le canal ; l’ISO rc3 déjà publiée ne l’intègre pas. Les installations historiques sont refusées par cette procédure rc3. La version 0.2.1-rc2 fournit un outil distinct `migrate_legacy.py`, utilisable uniquement après sauvegarde, identification stricte par empreintes privées et validation sur une copie de la configuration ; il conserve le mot de passe existant et les éléments de marque détectés. Une installation historique non reconnue doit être examinée individuellement.

## Préparer une future version

Sur une station de confiance, installez Python et `cryptography`. Augmentez strictement la séquence de version, conservez la compatibilité avec le moteur installé et préparez un lot dans un dossier qui n’existe pas encore :

```sh
python3 prepare_application_release.py . /chemin/lot /chemin/hors-depot/signature.pem 0.2.1 2 1 notes.txt
```

La commande demande la phrase de déchiffrement de la clé privée, construit `application.tar`, le signe et vérifie `release.json` et `release.sig`. Faites relire le code, les notes et les fichiers avant de publier ensemble ces trois pièces, avec exactement ces noms, dans une nouvelle publication GitHub. Ne publiez jamais la clé privée ou sa phrase. Vérifiez le lot sur une machine isolée et testez installation et reprise avant toute diffusion. Pour reconstruire une image neuve, mettez aussi à jour `VERSION`, `root/etc/panneau/app-version` et la séquence initiale de `panneau-initialize`.

Sur la station Windows qui a créé la clé, utilisez `prepare_windows_release.py` pour préparer un lot sans afficher sa phrase :

```powershell
python prepare_windows_release.py . C:\chemin\lot "$env:USERPROFILE\Documents\Codex\panneau-signature" 0.2.1 2 1 notes.txt
```

La clé privée est chiffrée et stockée dans `Documents/Codex/panneau-signature` sur la station de publication ; sa phrase est protégée par le compte Windows local. Le fichier `phrase.dpapi` ne peut normalement être déchiffré que par ce compte sur cette machine ; une copie de ce fichier seule ne constitue pas une sauvegarde portable. Un administrateur doit organiser une sauvegarde hors ligne et une procédure de rotation. La perte de cette clé empêche de signer les futures versions acceptées par les panneaux existants. Une clé compromise exige une migration de confiance par un canal indépendant ; les manifestes nouvellement signés n’expirent pas automatiquement.

## Vérifications et limites

Les tests automatisés couvrent notamment la signature, les archives invalides, les séquences, la reprise et l’amorçage. Sur une VM Debian 13 isolée, un lot signé a été installé, un lot défectueux a déclenché la restauration, une interruption simulée a été reprise après redémarrage, et l’amorçage rc3 a été exécuté deux fois en conservant les données de test. Ces essais ne qualifient pas le matériel physique ni toutes les personnalisations. Le contrôle automatique de santé vérifie la réponse HTTP de la page, pas toutes les fonctions métier.
