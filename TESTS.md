# Rapport de qualification • 18 décembre 2026

## Vérifications applicatives 0.2.4-rc1

Les contrôles de programmation couvrent le format historique, l’ordre des listes, les plages à cheval sur minuit, les chevauchements, les exceptions et l’expiration d’une annonce. Les essais de préparation H.264 vérifient la conservation des originaux, la résolution de la copie et l’annulation, même si un fichier temporaire reste momentanément verrouillé. Les contrôles Chromium sur 360, 768, 1280 et 1920 pixels dans les deux thèmes couvrent la programmation, l’aperçu portrait, la publication et les copies vidéo. Les données de ces essais sont synthétiques.

Debian résout l’installation de l’ISO hors ligne avec 217 paquets, dont FFmpeg et libx264. Cela ajoute 70 paquets aux 147 précédemment épinglés, sans remplacer de version dans le verrou existant. Les 219 empreintes des fichiers internes de l’ISO et les six empreintes des fichiers sur GitHub correspondent.

L’ISO finale a installé le système en UEFI sur un disque VirtIO vierge de 32 Gio. Après retrait de l’ISO, le système a démarré depuis le disque. La connexion avec empreinte HTTPS vérifiée, la reprise d’import, l’aperçu, la publication et la recherche d’un lot signé sur GitHub ont réussi. FFmpeg installé par l’ISO a encodé un clip synthétique muet en H.264, contrôlé avec FFprobe. Les essais supplémentaires sont allés jusqu’au choix du disque en BIOS avec ATA et en UEFI avec NVMe. Ces essais utilisent du matériel émulé.

Sur une VM équipée de la 0.2.3-rc1, un défaut de santé injecté avant validation a restauré le code précédent, la séquence et le contenu. L’installation suivante du lot signé final a réussi. Le contenu a été conservé, et HTTPS, l’import repris, l’aperçu et la publication du brouillon ont été vérifiés après mise à jour.

## Qualification de l’ISO 0.2.3-rc1

L’image corrigée a été installée avec QEMU en UEFI sur un disque VirtIO vierge de 32 Gio. Après lancement du chargeur EFI du disque, la VM a démarré sans l’image ISO. Le contrôle a couvert la connexion HTTPS avec empreinte relue en console, l’import repris après un fragment, l’aperçu d’une image, le planning hebdomadaire et la recherche de mises à jour sur GitHub. Un résolveur temporaire a compensé le DNS du réseau NAT de la VM.

L’assistant a reconnu un disque ATA en mode BIOS avec e1000 et un disque NVMe en UEFI sur Q35. Ces deux configurations ont été testées jusqu’au choix du disque. Les 149 empreintes internes de l’ISO et les neuf empreintes des fichiers sur GitHub ont été contrôlées. Les 48 tests automatisés, les 96 vérifications d’interface et la reprise d’un import interrompu dans le navigateur passent.

Une VM équipée de la 0.2.2-rc3 a installé le lot signé publié sur GitHub depuis l’API utilisée par l’interface. La version, la connexion HTTPS et le contenu de diffusion ont été vérifiés après la mise à jour.

## Rapport initial du 18 décembre 2026

**Décision du 18 décembre 2026 • usage interne en machine virtuelle uniquement.** Essais sur disques virtuels jetables. Aucun effacement ni redémarrage du boîtier de référence. L’audit a porté sur le matériel, le démarrage, les fichiers de programme, les services, les réseaux et les dépendances. Aucun examen exhaustif des secrets ni de tous les journaux privés.

## Environnement et portée

- Construction sous Debian 13 dans QEMU sur Windows. Accélération logicielle, réseau restreint, contrôleur de disque VirtIO. Les archives sont fournies à la machine de construction sur disque virtuel. Aucun disque physique présenté.
- Source Debian Live standard 13.8.0 amd64. Vérification SHA-512 de cette image et de l’image Debian générique de construction. Version 1.5.6 de xorriso. Contrôle de signature InRelease par sqv et comparaison de l’empreinte de Packages.xz. Les 147 fichiers supplémentaires ont été comparés aux empreintes de l’index. La signature de la liste des images Live reste à valider indépendamment avant diffusion.
- Version du noyau Live 6.12.117, Chromium 156.0.8078.79, OpenVPN 2.6.14 révision Debian 13u3. La référence utilise des révisions plus récentes. Ne pas traiter la base hors ligne comme un miroir de sécurité à jour.
- Contrôles en dehors de la VM sous Python 3.14 et Chrome 159. L’essai de l’interface simule les services. Le client de test Flask exécute le code web avec un répertoire temporaire, un fuseau de test et des secrets aléatoires. Il ne valide pas le serveur HTTPS réel.

## Résultats acquis

| Vérification | Résultat et limites |
|---|---|
| Exploitabilité du dépôt | Scripts Python compilés, paquet générique construit sans lecture des données client. La reconstruction native de bout en bout par build.sh dans une seconde VM reste à répéter. |
| Sélection de disque | Deux tests unitaires réussis. Rejet des disques amovibles, montés, trop petits, en usage complexe ou remplacés. Vérification d’une réponse négative et d’un chemin erroné. |
| Authentification et données | Comptes incorrects refusés, connexion valide acceptée, requêtes anonymes et requêtes de modification sans jeton refusées. Identifiants dans un lien et zoom invalide refusés. Site ajouté avec zoom 100 %, relu depuis le fichier. |
| Premier assistant web | Formulaire de connexion et parcours vers le premier site web testés avec données simulées aux largeurs 390 et 1 366 pixels, sans erreur JavaScript relevée. |
| Version candidate 1 | Noyau chargé en mode classique et UEFI. Le raccourci de montage Debian n’exécutait pas le script. Lancement manuel dans la VM classique. Disque VirtIO de 24 Gio confirmé, partitionné et formaté, copie de la racine et lecture des 147 archives locales. |
| Version candidate 2 | Les deux modes ont lancé le système Live. Déclenchement du service corrigé. Refus de l’exécution directe du fichier sous /run, confirmé par le code 203/EXEC. Lancement explicite par le shell testé sur console locale. |
| Données | Contrôle d’une liste positive de fichiers de programme et recherche de marqueurs connus. Pas de profil VPN, navigateur, clé privée de production ou état client dans les fichiers retenus. Ne vaut pas expertise forensique du système installé. |

## Version 0.1.0-rc3 et essais complémentaires

Image de 2 220 818 432 octets. Empreinte SHA-256 de référence interne, à conserver dans un registre de confiance avant toute distribution.

```
9c1ddf7f9cfcfce77bedc532275567510ac87a60d5df5444fb4f81f82ffd65f9
```

| Vérification | Résultat observé |
|---|---|
| Version candidate 1, fin du parcours manuel | Installation sur le disque virtuel, demande de redémarrage, puis démarrage en mode classique sans l’image. Chromium affiche « Panneau prêt » et l’adresse locale. Réponse 200 de la page web avec formulaire de connexion. Cette étape ne teste pas le lancement automatique de la version 1. |
| Version candidate 3, structure | Vérification globale avec Python et pycdlib. Les 149 empreintes du manifeste interne concordent. Les deux menus appellent le point d’entrée prévu. Comparaison exacte avec les fichiers install.py, hook et files.tar de construction. |
| Démarrage automatique | En mode classique et en mode UEFI, la version 3 arrive sans saisie au choix du disque. Aucun disque choisi par défaut. Les deux premières machines ont été arrêtées à cette étape. |
| Périmètre du paquet | Trois essais dans une copie temporaire. Les 31 fichiers attendus sont acceptés. Un fichier fictif auth.json en plus ou un fichier de programme manquant bloque la création. Le garde-fou ajouté au dépôt reproduit le même files.tar que celui de l’image. |
| Canal applicatif hors ligne | Cinq tests unitaires avec une paire Ed25519 éphémère, Python 3.14 et cryptography 50.0.0. Lot valide accepté. Clé incorrecte, manifeste modifié, archive modifiée, période invalide et compteurs incompatibles rejetés. Aucun déploiement, aucune migration de données, aucune clé commerciale créée. |

### Installation de la version 3 en mode UEFI

Le troisième essai sur disque vierge de 24 Gio a utilisé le mode réseau automatique, un clavier français, deux comptes distincts et aucun accès SSH. Le poste de test a envoyé les touches à la console virtuelle et validé explicitement la cible /dev/vda. Copie du système, installation des paquets locaux et arrêt pour redémarrage observés. Le système Live a signalé un périphérique de boucle occupé (/dev/loop0) lors de son arrêt et a affiché une demande de retrait du média. Le processus QEMU a quitté avec le code 0 avant la prise en compte de la touche Entrée. La continuité du redémarrage sur matériel reste à contrôler. Les deux étapes sont séparées dans le banc de test afin de retirer l’image avant le démarrage sur disque.

Les essais sur machines virtuelles reposent sur QEMU en émulation logicielle, deux processeurs virtuels et 2 800 Mio de mémoire. Les terminaux de test ne partagent aucun disque client. Les mots de passe de démonstration sont aléatoires et ne sont pas livrés. Les tests réseau passent par un transfert de port limité à la boucle locale du poste de test.

### Démarrage du disque et accès web

En mode UEFI, le micrologiciel virtuel a chargé GRUB sur le disque seul. Le réseau automatique a fourni une adresse privée. Chromium a affiché « Panneau prêt » avec le port 8443. La réponse web obtenue par la sonde de la machine virtuelle contient le formulaire de connexion et le code 200. Une tentative de sonde depuis un processus isolé distinct a expiré. Les contrôles suivants ont donc été lancés dans le même environnement que l’émulateur. Cela ne qualifie pas un accès depuis le réseau physique du client.

![Premier démarrage de la machine de test](accueil-uefi.png)

Après arrêt de l’émulateur, le même disque, sans le support d’installation, a démarré en mode classique. Chromium a affiché à nouveau l’adresse de gestion. L’outil test_https.py a obtenu les résultats suivants en connexion chiffrée TLS 1.3. La valeur de comparaison a été lue lors d’une première connexion locale. L’identité de la machine doit encore être validée par un canal indépendant.

| Contrôle | Attendu | Observé |
|---|---|---|
| Empreinte volontairement incorrecte | Arrêt avant requête web | Refus confirmé |
| / | 200, formulaire et en-têtes de protection | Conforme |
| /internal/welcome | 403, réservé au lecteur | Conforme |
| /api/state | 401, connexion requise | Conforme |
| /novnc/vnc.html | 401, connexion requise | Conforme |

Un avertissement du générateur de service SSH relatif au périphérique virtuel AF_VSOCK apparaît au démarrage. Il n’a pas bloqué le serveur web. Aucun accès SSH n’a été demandé. La connexion à distance avec clé reste à vérifier. Les redémarrages de laboratoire ne constituent pas une recette de persistance des médias ni des réglages utilisateur.

## Protocole reproductible avant validation client

1. Sur une VM Debian 13 dédiée, reconstruire avec le guide principal. Comparer les inventaires et contrôler l’ISO avec `python3 verify_iso.py panneau-0.1.0-rc3-amd64.iso`. Exécuter `python3 -B test_install.py` et, après installation des modules Python de l’application, `python3 -B test_app.py`.
2. Créer deux VM distinctes d’au moins 4 Gio, 2 cœurs, 32 Go et une carte réseau sur un commutateur interne. Configuration classique pour la première et UEFI sans démarrage sécurisé pour la deuxième. Retirer tout support partagé et toute route vers la production. Faire un instantané.
3. Démarrer depuis l’ISO sans Internet. Contrôler le refus d’un mauvais disque et restaurer l’instantané. Faire ensuite une installation complète autorisée sur le seul disque vide. Tester un serveur d’adresses local puis une adresse fixe sur la seconde VM. Vérifier masque, passerelle, résolution des noms et absence de trafic externe indispensable.
4. Redémarrer sans l’ISO. Vérifier qu’aucun utilisateur Live ne subsiste et que la session graphique ouvre le navigateur. Contrôler l’adresse affichée, l’empreinte du certificat, la connexion au panneau et les services selon ADMIN.md. Tester depuis un second sous-réseau non autorisé.
5. Sur deux installations neuves, comparer sans publier les valeurs les numéros de série, les identifiants machine, les empreintes des clés SSH et les certificats. Vérifier les listes vides, l’absence d’anciens cookies et de profils, l’absence de mot de passe commun et de règle administrateur sans mot de passe héritée.
6. Ajouter une image, une vidéo longue, un site, un tableau Grafana de laboratoire et un VPN de test. Vérifier rotation, zoom, lecture complète, connexion, console, graphiques et planning y compris minuit et changement d’heure. Redémarrer trois fois et comparer les réglages persistés.
7. Sur un instantané, simuler un dépôt système indisponible, une mise à jour concurrente, un paquet non authentifié et un manque d’espace. Contrôler la conservation des données après installation et le retour arrière. Refaire la recette pour le futur canal applicatif, avec une signature invalide puis une panne après bascule.
8. Sur un disque de rechange, restaurer une sauvegarde chiffrée, contrôler l’intégrité et documenter le délai. Répéter une remise à zéro après révocation des accès. Vérifier l’absence des données précédentes. Aucune fonction de réinitialisation en un clic n’est qualifiée.
9. Refaire sur clé USB et matériel réel, avec carte réseau filaire puis sans fil. Tester réveil, commandes d’écran et remontée d’état avec les adaptateurs cibles. Mesurer les températures, le décodage vidéo, les erreurs et la mémoire pendant 72 h. Bloquer la vente si un test critique échoue ou manque.


## Canal applicatif 0.2.0-rc1 — essais isolés

Quarante tests automatisés couvrent le lot, les signatures, les refus d’archives et de séquences, la reprise, l’amorçage, la fabrication et l’installateur ; `test_app.py` couvre aussi les protections de l’API. Sur une VM Debian 13.8 jetable, un lot signé de test a été installé et le service web a répondu ; un lot de test défectueux a déclenché le retour à l’ancien code et à la séquence précédente. Une transaction interrompue simulée a été reprise après redémarrage, avec vérification des fichiers et modes. Une installation rc3 reconstituée a été amorcée et la procédure relancée sans réinitialiser la séquence ni effacer les données de test. L’archive d’amorçage publiée a été vérifiée avec OpenSSL dans cette VM.

Ces essais n’établissent pas la compatibilité des panneaux historiques ou personnalisés, ni la qualification sur matériel physique. Le panneau historique accessible pendant les essais n’a pas été modifié. Le contrôle de santé automatique vérifie la réponse HTTP initiale et non l’ensemble des usages. Après publication, la VM a recherché et téléchargé le lot réel depuis GitHub, puis l’a installé avec succès après remise à zéro de la séquence sur cette VM jetable. Le service web et les données de test ont été contrôlés après installation.


## Compatibilité historique 0.2.1-rc1

Les essais automatisés couvrent la connexion héritée sans compte, la vérification des comptes configurés, l’extraction de marque et le refus d’une identité différente. Sur une VM Debian isolée reproduisant le panneau historique, la migration signée a conservé les données de test, la connexion par mot de passe, les permissions du dossier de configuration, le logo et les services web et HTTPS. Une installation volontairement défectueuse a restauré l’application précédente et les services. Le rendu du logo encapsulé a été vérifié avec Chromium. Ces résultats ne remplacent pas une sauvegarde et un contrôle de chaque panneau avant intervention.

La version 0.2.1-rc2 détecte le fuseau via systemd et ne dépend pas de la présence du fichier /etc/timezone.


## Interface 0.2.1-rc4

Les six rubriques ont été contrôlées dans Chromium avec des données synthétiques, aux largeurs 320, 390, 680, 850, 1024, 1050, 1366 et 1920 pixels, y compris avec des libellés longs. Les cartes de dépannage ont été alignées et le champ d’import adapté aux petits écrans. Aucun débordement horizontal ou erreur JavaScript n’a été observé dans ces scénarios.


## Médias 0.2.2-rc1

Tests automatisés de l’import fractionné, des droits, des limites d’espace et de taille, du contrôle de position, des aperçus et des requêtes HTTP partielles, du son et des plages quotidiennes, y compris à cheval sur minuit. Essai navigateur avec deux fichiers et plusieurs fragments. Sur le boîtier Celeron N3000, une vidéo synthétique MP4 H.264 720p de quatre secondes a été lue jusqu’au bout dans Chromium sans modifier la diffusion en cours. Ces essais ne qualifient ni tous les codecs, ni les vidéos de longue durée ou haute résolution.

La version 0.2.2-rc2 affiche un écran noir lorsque les contenus activés ne sont pas disponibles ; la page interne correspondante est inaccessible depuis le réseau.

## Lecture vidéo longue sur le panneau de test

Essais du 31 décembre 2026 sur Intel Celeron N3000, deux cœurs, Chromium 156 et écran configuré en 1920 × 1080. Les fichiers H.264 à 25 images/s sont synthétiques : une séquence animée de trois secondes a été répétée pour produire des fichiers de cinq minutes. La rotation applicative a été temporairement suspendue durant les mesures dans le navigateur kiosk réel, puis reprise ; l’état, le planning, l’authentification et les médias n’ont pas changé.

| Essai | Résultat dans le navigateur réellement affiché |
|---|---|
| 1080p, débit moyen 10,5 Mbit/s, cinq minutes | Lecture complète, 13 images perdues sur 7 500. |
| 4K, débit moyen 44,4 Mbit/s, cinq minutes | Après plus de cinq minutes de mesure, lecture encore à 4 min 31 s ; 2 140 images perdues sur 6 773. |
| Copie 1080p de la séquence 4K, H.264 CRF 23, 25 images/s | Sur environ 35 secondes en boucle, 32 images perdues sur 843 ; essai court, pas une qualification de tous les médias. |

Le navigateur en mode sans écran a donné des pertes beaucoup plus élevées ; ces résultats isolés ne représentent donc pas la sortie graphique réelle. Un pilote Intel extrait temporairement a permis un essai VA-API avec FFmpeg, mais Chromium a continué d’utiliser son décodeur logiciel pendant l’essai. Aucun pilote ni réglage graphique expérimental n’a été installé. L’écran utilisé ne permettait pas de vérifier une sortie 4K native. Ces observations ne garantissent pas la lecture d’autres codecs, débits, vidéos ou matériels.


## Tutoriel animé

Les animations sont capturées dans l’interface 0.2.2-rc2 avec des réponses et données fictives ; elles ne montrent pas un panneau client. L’archive d’amorçage 0.2.2-rc2 publiée, sa clé, sa signature et les empreintes des fichiers 0.1.0-rc3 ont été contrôlées. La préparation avec ce lot signé et les fichiers rc3 authentiques a été exercée sur un arbre temporaire avec commandes système simulées ; cet essai ne remplace pas une nouvelle installation complète en VM ou sur matériel.


## Installation depuis l’ISO et reprise HTTPS 0.2.2-rc3

L’ISO 0.1.0-rc3 a été vérifiée contre son empreinte et les deux parties publiées, puis installée en UEFI sur un disque virtuel vierge de 32 Gio. Après retrait de l’ISO, la VM a démarré sur le disque ; une connexion HTTPS et un contenu de test ont été créés. Le DNS fourni par le NAT QEMU ne répondant pas, un résolveur a été configuré temporairement dans la VM pour joindre GitHub.

L’amorçage 0.2.2-rc2 publié a installé le lot signé mais laissé le service HTTPS arrêté après le redémarrage du service web. Un correctif de dépendance systemd a rétabli HTTPS. Sur une seconde VM issue du même disque fraîchement installé, l’archive candidate 0.2.2-rc3 signée et servie localement a installé le lot avec les services web et HTTPS actifs ; le contenu et l’accès authentifié ont été conservés. Les 47 tests automatisés passent. Cet essai ne qualifie pas une installation physique ni tous les réseaux et personnalisations.

Après publication, une troisième copie vierge issue de la même installation a suivi les commandes du tutoriel : téléchargement depuis GitHub, contrôle de l’empreinte et de la signature, amorçage 0.2.2-rc3, recherche authentifiée d’une version et vérification de l’accès HTTPS. Le contenu de test et la connexion HTTPS étaient toujours présents après redémarrage ; SSH était désactivé à l’installation. Une autre copie, amorcée auparavant en 0.2.2-rc2 et corrigée localement pour HTTPS, a recherché et installé 0.2.2-rc3 depuis GitHub par l’API utilisée par l’interface ; ses contenus et l’accès HTTPS ont été conservés. Aucun nouveau lot ultérieur à 0.2.2-rc3 n’existait pour tester une autre installation après cet amorçage.
