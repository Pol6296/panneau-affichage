# Mises à jour de l’application

Le canal applicatif est distinct des mises à jour Debian. Dans **Dépannage → Mises à jour de l’application**, cliquez sur **Rechercher une version**, consultez les notes puis confirmez **Installer la version**. Le boîtier doit accéder à GitHub en HTTPS et disposer d’une horloge correcte. Le panneau vérifie la signature, l’intégrité, la compatibilité et le numéro de séquence avant installation. La diffusion peut être interrompue ; ne coupez pas l’alimentation. La récupération au démarrage restaure la version précédente si l’installation a été interrompue avant sa validation. Une sauvegarde de la machine reste nécessaire avant intervention.

La recherche comprend les versions candidates publiées. Elle examine les 30 publications les plus récentes et ignore celles sans lot applicatif. Une version candidate est destinée aux essais internes. Les données, comptes, certificats, réseau, profils, contenus et logo local sont conservés. Le modèle HTML est reconstruit avec la marque, le nom et le fuseau configurés ; les modifications manuelles libres du HTML ne sont pas fusionnées. Le moteur de mise à jour lui-même est figé dans ce format : une modification de ce moteur exige une migration distincte. Les services et configurations système ne sont pas inclus dans le lot applicatif.

## Équiper une installation 0.1.0-rc3 existante

La première installation du canal est une intervention locale d’administration. Elle est réservée à une installation Debian 13 amd64 **0.1.0-rc3 reconnue**, dont les fichiers applicatifs, le service web et l’interface correspondent à la version de référence. Une machine plus ancienne ou une interface modifiée librement est refusée : ne forcez pas la procédure. Avant l’intervention, sauvegardez et vérifiez la restauration conformément à [ADMIN.md](ADMIN.md#sauvegarde-avant-toute-intervention).

Pour une installation neuve issue de l’ISO 0.1.0-rc3, suivez la [procédure complète illustrée d’amorçage](TUTORIEL.md#5-installer-le-canal-de-mise-à-jour-après-une-installation-neuve). Elle utilise les pièces signées de la version 0.2.2-rc3, explique comment vérifier la clé et la signature avant extraction, puis installer le lot. Cette opération est à faire une seule fois ; les versions suivantes s’installent depuis l’interface.

Après interruption d’un amorçage déjà commencé, reprenez avec **exactement le même lot et la même clé**. Ne remplacez pas un ancien lot partiellement installé par le lot plus récent : le contrôle d’identité refuserait le changement et une intervention manuelle pourrait être nécessaire. Ne supprimez pas l’état de mise à jour pour forcer un retour en arrière.

Les images construites à partir du code de cette version intègrent le canal ; l’ISO rc3 déjà publiée ne l’intègre pas. Les installations historiques sont refusées par cette procédure rc3. La version 0.2.1-rc2 fournit un outil distinct `migrate_legacy.py`, utilisable uniquement après sauvegarde, identification stricte par empreintes privées et validation sur une copie de la configuration ; il conserve le mot de passe existant et les éléments de marque détectés. Une installation historique non reconnue doit être examinée individuellement.

## Rétablir HTTPS après un ancien amorçage

Sur une installation issue de l’ISO 0.1.0-rc3 amorcée avec l’archive **0.2.2-rc2 ou antérieure**, le redémarrage du service applicatif peut arrêter `panneau-nginx` sans le relancer. La nouvelle archive d’amorçage 0.2.2-rc3 corrige ce cas pour les nouvelles installations. Une mise à jour applicative seule ne modifie pas les services système existants : pour une installation déjà amorcée et concernée, appliquez une fois la correction suivante depuis la console Linux administrateur, avant une prochaine mise à jour si possible.

Après sauvegarde, exécutez :

```sh
sudo install -d -m 755 /etc/systemd/system/panneau-web.service.d
sudo sh -c 'p=/etc/systemd/system/panneau-web.service.d/panneau-nginx-restart.conf; if [ -e "$p" ] || [ -L "$p" ]; then echo "Fichier deja present : controle manuel necessaire"; exit 1; fi; printf "[Unit]\nWants=panneau-nginx.service\n" > "$p"; chmod 644 "$p"' &&
  sudo systemctl daemon-reload &&
  sudo systemctl start panneau-nginx.service &&
  sudo systemctl is-active panneau-web.service panneau-nginx.service
```

Les deux services doivent afficher `active`. Si le fichier existe déjà ou si une commande échoue, arrêtez-vous et faites examiner la configuration sans l’écraser. Vérifiez ensuite l’accès HTTPS et le contenu affiché. La procédure ne touche ni aux médias ni aux identifiants ; elle ne remplace pas une sauvegarde.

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
