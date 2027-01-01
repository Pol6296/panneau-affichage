# Télécharger et installer le panneau de A à Z

## Nouvelle installation avec l’ISO 0.2.4-rc1

L’image 0.2.4-rc1 intègre l’application et le canal signé. Téléchargez les fichiers `panneau-0.2.4-rc1-amd64.iso.001`, `panneau-0.2.4-rc1-amd64.iso.002` et `panneau-0.2.4-rc1-amd64.iso.sha256` dans le même dossier. [Publication 0.2.4-rc1](https://github.com/Pol6296/panneau-affichage/releases/tag/v0.2.4-rc1)

Sous Windows, ouvrez l’invite de commandes (`cmd`) dans le dossier. Sous Linux, utilisez un terminal dans ce même dossier. Choisissez un dossier sans image complète du même nom.

**Windows**

```bat
copy /b panneau-0.2.4-rc1-amd64.iso.001+panneau-0.2.4-rc1-amd64.iso.002 panneau-0.2.4-rc1-amd64.iso
certutil -hashfile panneau-0.2.4-rc1-amd64.iso SHA256
```

**Linux**

```sh
cat panneau-0.2.4-rc1-amd64.iso.001 panneau-0.2.4-rc1-amd64.iso.002 > panneau-0.2.4-rc1-amd64.iso
sha256sum -c panneau-0.2.4-rc1-amd64.iso.sha256
```

Comparez l’empreinte au fichier `.sha256` sous Windows. Sous Linux, le contrôle doit afficher `OK`. En cas de différence, retéléchargez les fichiers avant de poursuivre.

Suivez les sections 3 et 4 pour installer sur le disque dédié, puis passez directement à la section 6 après le redémarrage. Pour les mises à jour suivantes, suivez la section 7. Consultez les [prérequis matériels](NOUVEAUTES-0.2.4.md) avant de choisir un boîtier.

Dans **Diffusion**, vous pouvez créer une liste, vérifier son aperçu et la publier. La programmation accepte des plages hebdomadaires et des exceptions datées. Vous pouvez aussi régler un contenu de secours ou l’orientation, et préparer une copie plus légère d’une vidéo. [Utiliser la programmation et la préparation vidéo](NOUVEAUTES-0.2.4.md)

## Ancienne image 0.1.0-rc3

Les étapes 1 et 2 ci-dessous servent à télécharger et à vérifier l’image historique 0.1.0-rc3. Sur cette ancienne image, effectuez une fois l’amorçage de la section 5 après l’installation.

Ces versions candidates sont réservées aux essais internes. L’installation et le démarrage ont été vérifiés en machine virtuelle ; l’installation sur clé USB et mini-PC physique reste à valider. Commencez sur une machine virtuelle isolée, pas sur un ordinateur en service.

**Parcours :** télécharger l’image → la vérifier → installer sur un disque dédié → amorcer le canal de mise à jour → se connecter → utiliser et maintenir le panneau.

Les animations ci-dessous montrent l’interface récente dans un environnement de démonstration ; les noms, contenus, versions proposées et états sont fictifs.

## 1. Télécharger les fichiers

1. Ouvrez la [page de téléchargement de la version 0.1.0-rc3](https://github.com/Pol6296/panneau-affichage/releases/tag/v0.1.0-rc3).
2. En bas de la page, ouvrez **Assets** si nécessaire. Téléchargez ces trois fichiers dans le même dossier :
   - `panneau-0.1.0-rc3-amd64.iso.001` ;
   - `panneau-0.1.0-rc3-amd64.iso.002` ;
   - `panneau-0.1.0-rc3-amd64.iso.sha256`.
3. Prévoyez au moins 5 Go libres. Les deux parties représentent environ 2,22 Go au total. Les fichiers **Source code** contiennent le code source et ne remplacent pas l’image d’installation.

L’image est coupée en deux pour sa distribution. Il faut assembler les deux parties avant de pouvoir démarrer dessus.

## 2. Reconstituer et vérifier l’image

### Sous Windows

1. Dans l’Explorateur de fichiers, ouvrez le dossier contenant les trois fichiers téléchargés. Supprimez ou déplacez toute ancienne image complète du même nom.
2. Cliquez dans la barre d’adresse du dossier, saisissez `cmd` et appuyez sur Entrée pour ouvrir l’invite de commandes dans ce dossier.
3. Copiez puis exécutez ces commandes une par une :

```bat
copy /b panneau-0.1.0-rc3-amd64.iso.001+panneau-0.1.0-rc3-amd64.iso.002 panneau-0.1.0-rc3-amd64.iso
certutil -hashfile panneau-0.1.0-rc3-amd64.iso SHA256
```

Comparez la valeur affichée avec l’empreinte ci-dessous ou celle du fichier `.sha256` ouvert dans un éditeur de texte.

### Sous Linux

Dans un terminal ouvert dans le dossier des téléchargements :

```sh
cat panneau-0.1.0-rc3-amd64.iso.001 panneau-0.1.0-rc3-amd64.iso.002 > panneau-0.1.0-rc3-amd64.iso
sha256sum -c panneau-0.1.0-rc3-amd64.iso.sha256
```

La commande de vérification doit indiquer `OK`.

**Empreinte SHA-256 de l’image complète :**

```text
9c1ddf7f9cfcfce77bedc532275567510ac87a60d5df5444fb4f81f82ffd65f9
```

Si la vérification échoue, arrêtez-vous et retéléchargez les fichiers. Une empreinte publiée au même endroit que l’image détecte une corruption, mais ne prouve pas à elle seule sa provenance : pour une vérification d’authenticité, obtenez une référence fiable par un autre canal.

## 3. Préparer une machine de test

**Méthode recommandée : machine virtuelle.** Dans votre logiciel de virtualisation, créez une VM Debian 64 bits avec deux processeurs virtuels, 4 Gio de mémoire, un seul disque virtuel vierge de 32 Go et une carte réseau sur un réseau de test. Montez le fichier ISO complet dans son lecteur optique virtuel et démarrez la VM. Le démarrage sécurisé n’est pas validé.

**Mini-PC de test :** après validation par le responsable du pilote, utilisez une clé USB de 8 Go minimum. Avec un outil de création de support approuvé, écrivez l’ISO complet en mode image disque : copier le fichier sur la clé ne suffit pas. **La clé sera effacée.** Branchez un écran, un clavier et un câble réseau, et débranchez les autres disques. Démarrez sur la clé. Cette méthode sur matériel physique reste à valider.

## 4. Installer le système

1. Dans le menu de démarrage, sélectionnez **Panneau - Installation locale**.
2. Repérez le disque cible grâce à son modèle, sa capacité et, si disponible, son numéro de série. Saisissez son chemin complet. Utilisez uniquement un disque dédié et vierge.
3. Choisissez le nom de la machine, la langue et le fuseau horaire. Par exemple : `ecran-accueil`, `fr_FR`, `Europe/Paris`.
4. Sélectionnez l’interface Ethernet du réseau de gestion. Choisissez `dhcp` pour une attribution automatique ; en mode `fixe`, renseignez l’adresse privée, le masque, la passerelle et les serveurs DNS.
5. Créez le compte Linux et le compte web avec deux mots de passe différents d’au moins 14 caractères, sans deux-points. Conservez-les en lieu sûr. Pour le premier essai, laissez SSH désactivé.
6. Relisez le disque sélectionné. **La confirmation efface l’intégralité de ce disque.** Saisissez la formule exacte affichée seulement si vous êtes certain du choix ; sinon, appuyez sur Entrée sans rien saisir pour annuler.
7. Attendez la fin de l’installation. À l’invite **Please remove the live-medium**, retirez la clé ou déconnectez l’ISO du lecteur virtuel, puis appuyez sur Entrée si nécessaire. Si le menu revient, démarrez sur le disque installé.

## 5. Installer le canal de mise à jour après une installation neuve

**Cette étape est indispensable une seule fois après l’installation depuis l’ISO 0.1.0-rc3 publiée.** Elle installe l’application 0.2.2-rc3 et le canal des futures mises à jour ; elle ne repartitionne pas le disque. Elle concerne uniquement une installation 0.1.0-rc3 reconnue et non modifiée. Si votre panneau possède déjà la rubrique **Dépannage → Mises à jour de l’application**, passez à la section 6. Pour un panneau historique ou personnalisé, ne forcez pas la procédure : consultez le [guide d’amorçage](MISE-A-JOUR-APPLICATION.md).

Avant de commencer, effectuez une [sauvegarde vérifiée](ADMIN.md#sauvegarde-avant-toute-intervention). Le panneau doit accéder à GitHub en HTTPS et son horloge doit être correcte. Connectez-vous sur sa console locale avec le compte Linux administrateur créé à l’installation ; ce n’est pas le compte web. Il faut `sudo`, Python 3, OpenSSL et l’accès à Internet. Les commandes ci-dessous téléchargent le lot de la [version 0.2.2-rc3](https://github.com/Pol6296/panneau-affichage/releases/tag/v0.2.2-rc3).

1. Ouvrez un terminal sur le panneau, puis passez administrateur :

```sh
sudo -i
install -d -m 700 /var/lib/panneau-bootstrap-0.2.2-rc3
cd /var/lib/panneau-bootstrap-0.2.2-rc3
```

2. Téléchargez les trois fichiers dans ce dossier protégé :

```sh
python3 - <<'PY'
import urllib.request
base = 'https://github.com/Pol6296/panneau-affichage/releases/download/v0.2.2-rc3/'
for nom in ('bootstrap-panneau-0.2.2-rc3.tar.gz', 'bootstrap-panneau-0.2.2-rc3.sig', 'trusted.pem'):
    urllib.request.urlretrieve(base + nom, nom)
    print('Telecharge :', nom)
PY
```

3. **Avant toute extraction**, affichez l’empreinte de la clé :

```sh
openssl pkey -pubin -in trusted.pem -outform DER | sha256sum
```

Elle doit correspondre à la valeur suivante **et** à une référence obtenue par un canal indépendant de ce dépôt :

```text
35f0b08f3287a4e8e859dc93b512396aed6c5f54faa1b2e77d5d89008cae7e8e
```

4. Si les empreintes concordent, vérifiez la signature, extrayez puis lancez l’amorçage. Les `&&` arrêtent la suite si la vérification ou l’extraction échoue :

```sh
openssl pkeyutl -verify -pubin -inkey trusted.pem -rawin -in bootstrap-panneau-0.2.2-rc3.tar.gz -sigfile bootstrap-panneau-0.2.2-rc3.sig &&
  tar -xzf bootstrap-panneau-0.2.2-rc3.tar.gz &&
  python3 -I /var/lib/panneau-bootstrap-0.2.2-rc3/bootstrap_app_update.py /var/lib/panneau-bootstrap-0.2.2-rc3/lot /var/lib/panneau-bootstrap-0.2.2-rc3/trusted.pem 35f0b08f3287a4e8e859dc93b512396aed6c5f54faa1b2e77d5d89008cae7e8e /var/lib/panneau-bootstrap-0.2.2-rc3/old-template.html
```

La vérification doit afficher `Signature Verified Successfully`. Attendez la fin sans couper l’alimentation. Quittez la session root avec `exit`. En cas de refus, de signature invalide ou d’empreinte différente, arrêtez-vous et conservez le message ; ne modifiez pas les fichiers pour contourner le contrôle. Après une interruption, reprenez avec **le même lot**, comme indiqué dans le [guide d’amorçage](MISE-A-JOUR-APPLICATION.md).

## 6. Se connecter et afficher un contenu

1. Au démarrage, l’écran affiche **Panneau prêt** et une adresse de gestion. Notez l’adresse complète, y compris `https://` et le port `8443`.
2. Depuis un ordinateur situé sur le même sous-réseau, ouvrez cette adresse dans un navigateur. Avant de vous connecter, faites vérifier l’empreinte du certificat par le technicien via un canal fiable ; la commande de vérification sur la console locale figure dans le [guide d’administration](ADMIN.md#exploitation-locale).
3. Connectez-vous avec le **compte web** créé lors de l’installation.
4. Dans **Configurer le premier affichage**, choisissez **Image ou vidéo**. Si l’assistant a été fermé, ouvrez **Diffusion**.
5. Sélectionnez une image JPG ou PNG et cliquez sur **Importer**. Choisissez **Un seul contenu**, sélectionnez l’image et cliquez sur **Appliquer sur l’écran**.
6. Vérifiez que l’image apparaît sur l’écran connecté au panneau.

![Animation de démonstration : importer un média, choisir la rotation et appliquer sur l’écran](docs/animations/diffusion.gif)

### Photos et vidéos dans une entrée

Dans **Diffusion**, sélectionnez une ou plusieurs images ou vidéos puis cliquez sur **Importer**. Les formats acceptés sont JPG, PNG, GIF, WebP, MP4 et WebM. Chaque fichier peut atteindre 64 Gio si le disque dispose de suffisamment de place ; 2 Gio sont conservés libres. Gardez la page ouverte pendant l’import. Une interruption conserve les médias déjà importés ; les fragments abandonnés sont nettoyés lors d’un prochain import après 24 heures.

Choisissez **Rotation**, cochez les contenus à diffuser, réglez leur ordre et la durée des images, puis cliquez sur **Appliquer sur l’écran**. L’option permettant de laisser une vidéo se terminer est activée par défaut. Le son est désactivé par défaut ; cochez **Activer le son des vidéos** si nécessaire. Pour chaque média, le bouton **Modifier** permet d’obtenir un aperçu, de choisir son ajustement et de définir une plage quotidienne facultative ; deux champs vides signifient aucune restriction. Une plage peut traverser minuit et sa fin interrompt la vidéo en cours. Ces horaires utilisent le fuseau du panneau. Si aucun contenu activé n’est disponible pour l’horaire courant, l’écran devient noir jusqu’au prochain contenu programmé. Le **planning hebdomadaire** gère séparément le signal vidéo de l’écran.

La qualité lisible dépend du codec, de la résolution, du débit et du matériel : aucune prise en charge universelle ne peut être garantie. Sur un boîtier modeste, commencez par MP4 H.264 en 720p et vérifiez le résultat sur l’écran. L’aperçu sur votre ordinateur ne garantit pas la lecture sur le boîtier. Si un fichier ne se lit pas ou saccade, consultez le [guide de préparation vidéo](GUIDE-VIDEO.md) pour créer une copie adaptée. Testez vos médias et leur enchaînement avant une diffusion publique.

### Programmer les horaires de l’écran

Dans **Planning**, activez le planning hebdomadaire, choisissez une semaine type ou modifiez les plages de chaque jour, puis cliquez sur **Enregistrer le planning**. Une plage peut traverser minuit. Ce planning commande le **signal vidéo de l’écran** ; les plages quotidiennes propres à chaque média se règlent dans **Diffusion → Modifier**.

![Animation de démonstration : activer et enregistrer un planning hebdomadaire](docs/animations/planning.gif)

## 7. Mettre à jour une application déjà équipée

Une fois le canal installé, il n’est plus nécessaire de télécharger ou de réinstaller l’ISO à chaque nouvelle fonctionnalité. Avant une intervention, conservez une sauvegarde vérifiée ; laissez le panneau alimenté et connecté à Internet.

1. Connectez-vous à l’adresse HTTPS du panneau avec le compte web.
2. Ouvrez **Dépannage**, puis la carte **Mises à jour de l’application**. Celle-ci est différente de la carte **Mises à jour du système**, qui concerne Debian.
3. Notez la **version installée** et cliquez sur **Rechercher une version**. Si une version est proposée, lisez ses notes.
4. Cliquez sur **Installer la version** et confirmez. La diffusion peut être interrompue : ne débranchez pas le boîtier pendant l’opération.
5. Attendez la fin, actualisez la page si nécessaire et vérifiez la version installée, les contenus, le planning et l’écran. Une nouvelle recherche permet de confirmer qu’aucune version plus récente n’est proposée.

![Animation de démonstration : rechercher et installer une mise à jour applicative](docs/animations/maj.gif)

L’animation simule une mise à jour et ses numéros de version. En cas d’échec ou d’interruption, ne supprimez pas l’état de mise à jour et ne relancez pas l’installation de l’ISO : consultez le [guide des mises à jour](MISE-A-JOUR-APPLICATION.md) et les journaux. Le canal vérifie notamment la signature et l’intégrité du lot ; une récupération au démarrage existe pour les transactions interrompues avant validation, mais elle ne remplace pas une sauvegarde.

## 8. En cas de problème

- **Téléchargement incomplet ou erreur de vérification :** vérifiez que les deux parties sont dans le même dossier, réassemblez-les dans le bon ordre et comparez à nouveau l’empreinte.
- **Le menu d’installation revient :** retirez la clé ou déconnectez l’ISO virtuel, puis choisissez le disque interne au démarrage.
- **Aucune adresse affichée :** contrôlez le câble ou la carte réseau virtuelle et l’attribution d’une adresse privée.
- **Page inaccessible :** vérifiez que le poste de gestion est sur le même sous-réseau et que l’adresse commence par `https://` et se termine par `:8443`. Si le certificat ne correspond pas à l’empreinte vérifiée, interrompez la connexion. N’exposez pas le port de gestion sur Internet.
- **Page devenue inaccessible après un ancien amorçage :** si l’archive utilisée était 0.2.2-rc2 ou antérieure, suivez le contrôle local [Rétablir HTTPS après un ancien amorçage](MISE-A-JOUR-APPLICATION.md#rétablir-https-après-un-ancien-amorçage).
- **Téléchargement impossible ou nom GitHub introuvable :** contrôlez la connexion Internet, le DNS et l’heure du panneau. En machine virtuelle, vérifiez aussi le réseau NAT et le résolveur fournis par l’hyperviseur ; ne désactivez pas la vérification HTTPS ou la signature pour contourner l’erreur.
- **Aucune carte de mise à jour applicative :** l’ISO 0.1.0-rc3 ne contient pas le canal ; effectuez l’amorçage de la section 5 sur une installation reconnue.
- **Aucune version proposée :** vérifiez l’accès HTTPS à GitHub, l’horloge et la version installée ; le panneau peut déjà être à jour.
- **Installation interrompue :** notez l’étape et le message sans photographier les mots de passe. Conservez le disque virtuel pour diagnostic.

Pour aller plus loin : [installation détaillée](CLIENT.md), [administration et maintenance](ADMIN.md), [tests et limites](TESTS.md).
