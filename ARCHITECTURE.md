# Du boîtier de supervision au produit installable

État étudié le 18 décembre 2026. Décision proposée pour la série pilote.

## Décision

Conserver le socle Debian 13 stable sur processeur x86 à 64 bits. Construire un support hybride à partir de Debian Live standard, sans bureau généraliste. Utiliser un assistant local qui recopie le système de fichiers compressé d’origine, installe les paquets locaux puis crée les identités de la machine cible. La production n’est ni le modèle du disque ni un serveur de téléchargement. Aucune connexion au client d’origine n’est nécessaire.

| Méthode | Matériel varié | Hors ligne | Risque de reprise de données | Décision |
|---|---|---|---|---|
| Copie du disque existant | Faible | Oui | Très élevé, y compris anciennes sauvegardes | Écartée |
| Installation réseau Debian avec réponses prédéfinies | Bon | Dépend du miroir | Faible | Utile pour un atelier connecté |
| Debian Live et paquets épinglés | Bon après validation du démarrage | Oui, à qualifier | Faible avec liste explicite des fichiers | Retenue |
| Deux systèmes complets alternés | Bon après qualification | Oui | Faible si les données sont séparées | À étudier avant un déploiement sans technicien |

## Audit de la référence

Audit en lecture seule. La référence Gigabyte à processeur Celeron N3000 dispose de 3,7 Gio de mémoire utilisable et d’un disque de 167,7 Gio. Debian 13.8 utilise le noyau 6.12.121, une partition système EFI de 976 Mio, une racine ext4 et 1,8 Gio d’échange. L’image Live officielle retenue utilise pour sa part le noyau 6.12.117. Il faut actualiser ce noyau et vérifier les avis de sécurité avant toute livraison. Les 670 paquets recensés sur le boîtier ne sont pas un manifeste à recopier.

Le service web associe Flask, Waitress et des tâches de fond pour la lecture et le planning. La base SQLite conserve les mesures. Le gestionnaire de connexion LightDM lance Openbox, puis Chromium en plein écran sur une session X11. Le serveur Nginx publie l’interface chiffrée sur le port 8443. Le serveur local 8089 et le contrôle Chromium 9222 écoutent sur la boucle locale. Le partage d’écran x11vnc passe par des sockets Unix et websockify. Le réseau privé virtuel (VPN) repose sur OpenVPN, avec un assistant privilégié de validation des profils. Grafana est un service distant. Les tableaux ne sont pas embarqués.

Le boîtier d’origine associe le serveur web à une adresse et à un sous-réseau fixes. Le réveil réseau utilise une carte nommée en dur. Le code contient un nom d’hôte, un lieu météo et un fuseau imposés. Les règles administrateur, certificats, profils, sauvegardes, navigateur et historiques sont à exclure. La collecte a visé les fichiers applicatifs et les paramètres de service, sans inventaire du contenu privé des clients. Aucun test de restauration de la production n’a été effectué.

## Répartition des responsabilités

| Emplacement | Rôle | Politique |
|---|---|---|
| /opt/panneau | Code et interface | Propriété de root, compilation et tests avant diffusion |
| /etc/panneau | Marque, réseau choisi, fuseau, numéro de série et certificat | Paramètres créés localement, clé privée exclue de tout paquet |
| /var/lib/panneau | Médias, planning, mots de passe hachés, sessions et mesures | Accès réservé au compte applicatif. Séparer le navigateur de ce compte avant vente |
| /etc/panneau-vpn | Profils, identifiants, anciennes versions | Accès administrateur uniquement, chiffrement du disque à qualifier |
| /var/lib/panneau-updates | État des opérations système | Écrit par le service privilégié, lu par l’administration |
| /run | Adresse courante, sockets et fichiers temporaires | Recréés au démarrage |

Les données sont séparées par répertoire. La version candidate ne comporte ni volume chiffré ni partition dédiée aux données. Une réinstallation détruit les données locales. La gestion du réseau utilise NetworkManager. Un service découvre l’adresse privée, prépare le certificat et restreint Nginx au sous-réseau directement connecté. Les adresses publiques sont refusées. Pour le support distant, prévoir un réseau de gestion privé avec authentification renforcée. Ne publier aucun port sur Internet.

## Qualification matérielle proposée

Les valeurs ci-dessous sont des hypothèses de dimensionnement, à mesurer. La sélection de disque accepte au moins 15 Gio binaires. Réserver davantage pour les médias et les mises à jour.

| Usage | Processeur et mémoire | Stockage et écran |
|---|---|---|
| Démonstration | 2 processeurs virtuels, 4 Gio | 32 Go, affichage virtuel 1 920 × 1 080 |
| Première série | Intel N100 ou N150, ou AMD récent avec circuit graphique intégré, 8 Gio | Disque à mémoire flash de 64 Go, Ethernet gigabit, 1 920 × 1 080 |
| Vidéos 4K ou tableaux lourds | 4 cœurs ou plus, 16 Gio, décodage matériel vérifié | 128 Go, sortie 3 840 × 2 160 à la fréquence requise |

Le N3000 constitue un cas limite. Mesurer les images perdues, la charge et la mémoire pendant 72 h avec les contenus réels. Vérifier les disques SATA et NVMe, les modes classique et UEFI (interface de micrologiciel extensible unifiée), les cartes réseau et le retour après coupure de courant. Démarrage sécurisé non qualifié. Ne pas modifier automatiquement les réglages du micrologiciel. Tester les pilotes et l’autorisation de redistribution de chaque micrologiciel.

La présence d’une interface de réveil réseau (Wake-on-LAN), d’un contrôleur d’électronique grand public HDMI-CEC ou d’un canal de commande de moniteur DDC/CI n’implique pas que la veille et le réveil physiques fonctionnent. Conserver un état inconnu en l’absence de retour fiable. Le pilote sonde les capacités, sans garantir la mise sous tension. Tester une coupure réelle et le retour d’état avant toute promesse commerciale. Le réseau sans fil de la première version vise WPA2 personnel, à valider par carte et pilote.

Pour Raspberry Pi, maintenir le même code Python et une image disque distincte sur Raspberry Pi OS Lite 64 bits. Tester séparément chargeur, micrologiciels, accélération vidéo, services graphiques et commandes de l’écran sur Pi 4 et 5. Ne pas utiliser l’image x86 sur une carte ARM. Source https://www.raspberrypi.com/software/operating-systems/

## Mise à jour et reprise

Le panneau gère les paquets Debian. Il faut encore qualifier les installations et la reprise sur la nouvelle cible. Un retour à la version précédente de tous les paquets Debian n’est pas garanti. Avant les mises à niveau critiques, conserver une sauvegarde restaurable et un noyau précédent amorçable. Pour une série administrée à distance, préférer deux partitions système alternées avec compteur de démarrages, validation de santé et bascule automatique.

Pour le produit, utiliser des versions immuables sous /opt/panneau/releases, un lien current et une version précédente conservée. Prévoir un manifeste signé contenant version, architecture, version minimale, empreinte, date d’expiration, notes et schéma de données. Le serveur web ne détient aucune clé de signature. Un service isolé vérifie la signature avec la clé publique épinglée, interdit les retours non autorisés, prépare la version, sauvegarde les données et teste la migration sur une copie. Basculer le lien atomiquement puis vérifier le service web, le lecteur, la session graphique et le planning. En cas d’échec, revenir à la version précédente et restaurer la copie compatible. Un changement de schéma irréversible interdit la bascule automatique sans sauvegarde vérifiée. Ne pas faire dépendre la diffusion d’un serveur de licences.

Le canal applicatif, avec recherche depuis l’interface, historique et restauration, est une spécification. Il n’est pas opérationnel dans ce lot. Pour la sécurité des archives Debian, voir https://manpages.debian.org/trixie/apt/apt-secure.8.en.html

## Plan de mise en série

1. **Laboratoire.** Construire et amorcer l’image. Installer deux machines vierges, comparer leurs identités, tester les annulations et obtenir une première connexion hors ligne.
2. **Pilote interne.** Qualifier trois familles de matériel, contrôler le rendu, la connexion au VPN et les vidéos, vérifier la conservation des données. Reprendre le test de démarrage à froid du Gigabyte.
3. **Sécurité.** Séparer les comptes navigateur et administration. Isoler la console distante et limiter l’accès à l’interface de débogage. Tester les règles de pare-feu, le renouvellement des certificats, les sauvegardes chiffrées et le retour arrière. Obtenir une revue indépendante.
4. **Distribution.** Mettre en place les versions signées, les canaux pilote et stable, l’archivage des sources et les licences. Vérifier les droits de marque, la protection des données, les obligations de suivi des vulnérabilités et la durée de support.
5. **Parc.** Ajouter un inventaire central avec enrôlement explicite et communication sortante uniquement. Prévoir une licence signée utilisable hors ligne, l’import et l’export versionnés, la réinitialisation et les diagnostics expurgés. Le numéro de série aléatoire local ne constitue pas un contrôle de licence.

La décision de commercialisation exige un procès-verbal de recette, une procédure de récupération éprouvée et un responsable identifié pour les correctifs.
