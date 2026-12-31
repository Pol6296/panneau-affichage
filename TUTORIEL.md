# Télécharger et installer le panneau de A à Z

Ce guide concerne la version **0.1.0-rc3**, une version candidate réservée aux essais internes. L’installation et le démarrage ont été vérifiés en machine virtuelle ; l’installation sur clé USB et mini-PC physique reste à valider. Commencez sur une machine virtuelle isolée, pas sur un ordinateur en service.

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

## 5. Se connecter et afficher un contenu

1. Au démarrage, l’écran affiche **Panneau prêt** et une adresse de gestion. Notez l’adresse complète, y compris `https://` et le port `8443`.
2. Depuis un ordinateur situé sur le même sous-réseau, ouvrez cette adresse dans un navigateur. Avant de vous connecter, faites vérifier l’empreinte du certificat par le technicien via un canal fiable ; la commande de vérification sur la console locale figure dans le [guide d’administration](ADMIN.md#exploitation-locale).
3. Connectez-vous avec le **compte web** créé lors de l’installation.
4. Dans **Configurer le premier affichage**, choisissez **Image ou vidéo**. Si l’assistant a été fermé, ouvrez **Diffusion**.
5. Sélectionnez une image JPG ou PNG et cliquez sur **Importer**. Choisissez **Un seul contenu**, sélectionnez l’image et cliquez sur **Appliquer sur l’écran**.
6. Vérifiez que l’image apparaît sur l’écran connecté au panneau.

### Photos et vidéos dans une entrée

Dans **Diffusion**, sélectionnez une ou plusieurs images ou vidéos puis cliquez sur **Importer**. Les formats acceptés sont JPG, PNG, GIF, WebP, MP4 et WebM. Chaque fichier peut atteindre 64 Gio si le disque dispose de suffisamment de place ; 2 Gio sont conservés libres. Gardez la page ouverte pendant l’import. Une interruption conserve les médias déjà importés ; les fragments abandonnés sont nettoyés lors d’un prochain import après 24 heures.

Choisissez **Rotation**, cochez les contenus à diffuser, réglez leur ordre et la durée des images, puis cliquez sur **Appliquer sur l’écran**. L’option permettant de laisser une vidéo se terminer est activée par défaut. Le son est désactivé par défaut ; cochez **Activer le son des vidéos** si nécessaire. Pour chaque média, le bouton **Modifier** permet d’obtenir un aperçu, de choisir son ajustement et de définir une plage quotidienne facultative ; deux champs vides signifient aucune restriction. Une plage peut traverser minuit et sa fin interrompt la vidéo en cours. Ces horaires utilisent le fuseau du panneau. Si aucun contenu activé n’est disponible pour l’horaire courant, l’écran devient noir jusqu’au prochain contenu programmé. Le **planning hebdomadaire** gère séparément le signal vidéo de l’écran.

La qualité lisible dépend du codec, de la résolution, du débit et du matériel : aucune prise en charge universelle ne peut être garantie. Sur un boîtier modeste, commencez par MP4 H.264 en 720p et vérifiez le résultat sur l’écran. L’aperçu sur votre ordinateur ne garantit pas la lecture sur le boîtier. Si un fichier ne se lit pas ou saccade, convertissez-le avec un outil adapté en MP4 H.264 à une résolution ou un débit plus faibles. Testez vos médias et leur enchaînement avant une diffusion publique.

## 6. En cas de problème

- **Téléchargement incomplet ou erreur de vérification :** vérifiez que les deux parties sont dans le même dossier, réassemblez-les dans le bon ordre et comparez à nouveau l’empreinte.
- **Le menu d’installation revient :** retirez la clé ou déconnectez l’ISO virtuel, puis choisissez le disque interne au démarrage.
- **Aucune adresse affichée :** contrôlez le câble ou la carte réseau virtuelle et l’attribution d’une adresse privée.
- **Page inaccessible :** vérifiez que le poste de gestion est sur le même sous-réseau et que l’adresse commence par `https://` et se termine par `:8443`. Si le certificat ne correspond pas à l’empreinte vérifiée, interrompez la connexion. N’exposez pas le port de gestion sur Internet.
- **Installation interrompue :** notez l’étape et le message sans photographier les mots de passe. Conservez le disque virtuel pour diagnostic.

Pour aller plus loin : [installation détaillée](CLIENT.md), [administration et maintenance](ADMIN.md), [tests et limites](TESTS.md).
