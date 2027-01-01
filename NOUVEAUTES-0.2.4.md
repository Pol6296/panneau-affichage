# Panneau 0.2.4-rc1

## Préparer puis publier une diffusion

Dans **Diffusion**, ouvrez **Programmation** pour créer vos listes et leur donner un ordre. Les photos acceptent une durée par entrée. Le bouton d’aperçu permet de vérifier le cadrage d’un contenu du brouillon avant de publier. Les listes, les exceptions et l’orientation prennent effet à la publication. Le tableau de bord indique le dernier état mesuré du kiosque, le prochain contenu prévisible, le signal et les erreurs détectées.

Une fermeture datée désactive la diffusion pour la journée, y compris les annonces. Pendant une plage ouverte, l’annonce prime sur la liste datée, la plage hebdomadaire puis la liste par défaut. Les horaires utilisent le fuseau du panneau. En l’absence d’une liste applicable, la configuration historique continue de fonctionner lorsqu’aucune programmation hebdomadaire ne la remplace.

Choisissez une image, une vidéo locale ou un texte pour le secours. Le kiosque détecte les erreurs de lecture, les vidéos bloquées et certaines erreurs explicites de Chromium. Un site peut afficher sa propre page d’erreur comme une page normale. Certains sites bloquent les aperçus intégrés. Ouvrez-les séparément pour les vérifier.

L’orientation 90° ou 270° fait pivoter le rendu dans Chromium. Le réglage agit sur le contenu et conserve le mode vidéo du moniteur. Vérifiez le cadrage sur votre matériel, en particulier pour les sites dont la disposition dépend des dimensions internes du navigateur.

## Préparer une vidéo

Sélectionnez une vidéo dans **Diffusion**, puis lancez une préparation 720p ou 1080p. Une conversion s’exécute à la fois, avec une priorité réduite et une réserve d’espace disque. Une fois la copie prête, ajoutez-la à la bibliothèque ou choisissez de la diffuser à la place du fichier d’origine. La copie ajoutée arrive désactivée. Le fichier d’origine reste disponible.

L’ISO embarque FFmpeg. Pour un panneau mis à jour avec le lot applicatif, ce bouton apparaît si FFmpeg et FFprobe sont déjà disponibles. Le lot signé modifie les fichiers de l’application. Les paquets Debian relèvent de la maintenance système. Sur un boîtier peu puissant, commencez par 720p H.264 et mesurez la fluidité sur le moniteur utilisé.

## Installer ou mettre à jour

L’image vise les PC Debian 13 x86-64. Prévoyez un disque dédié de 32 Gio et 4 Gio de mémoire pour le parcours de test. Vérifiez le contrôleur, le réseau, le micrologiciel et la sortie vidéo sur chaque nouveau modèle. ARM, les systèmes 32 bits et Secure Boot nécessitent leur propre qualification. [Installation et mise à jour](TUTORIEL.md)

Pour une installation déjà équipée du canal signé, ouvrez **Dépannage → Mises à jour de l’application**. Faites une recherche et lisez les notes avant l’installation. La carte suit le service pendant l’opération et vérifie la reprise de l’accès et des services après reconnexion. La sauvegarde des contenus comprend aussi la programmation dans `program.json`. [Sauvegardes et outils d’administration](NOUVEAUTES-0.2.3.md)
