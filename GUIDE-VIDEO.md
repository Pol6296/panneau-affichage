# Préparer une vidéo pour le panneau

La lecture dépend du boîtier, de l’écran et de la vidéo : la résolution seule ne suffit pas à garantir la fluidité. Testez le fichier complet sur le panneau avant une diffusion publique. Une vidéo très longue peut demander beaucoup de temps de transfert et de stockage.

Sur le panneau de test équipé d’un Intel Celeron N3000 et d’un écran 1080p, une vidéo synthétique H.264 1080p à 25 images par seconde a été lue pendant cinq minutes avec très peu d’images perdues. Une vidéo synthétique H.264 4K à 25 images par seconde a provoqué de fortes saccades. La sortie du panneau de test était en 1080p : cet essai ne qualifie pas un écran 4K natif ni tous les fichiers ou codecs.

## Créer une copie 1080p

Pour ce type de boîtier, si une vidéo 4K saccade, créez une copie MP4 H.264 1080p à 25 images par seconde sur un ordinateur suffisamment puissant. **Conservez l’original** : la copie a une résolution, une fréquence d’images et une compression différentes. La conversion peut prendre beaucoup de temps et nécessite de l’espace libre.

1. Installez FFmpeg sur votre ordinateur si nécessaire. Sa [page de téléchargement](https://ffmpeg.org/download.html) indique notamment des distributions pour Windows. Vérifiez que la commande `ffmpeg -version` fonctionne dans PowerShell ou le terminal.
2. Placez la vidéo dans un dossier et ouvrez un terminal dans ce dossier. Dans l’exemple ci-dessous, remplacez `original.mp4` par son nom. Choisissez un nom de sortie différent qui n’existe pas encore.
3. Lancez :

   ```powershell
   ffmpeg -i "original.mp4" -vf "scale=1920:1080:force_original_aspect_ratio=decrease:force_divisible_by=2" -r 25 -c:v libx264 -preset veryfast -crf 23 -pix_fmt yuv420p -c:a aac -movflags +faststart "panneau-1080p.mp4"
   ```

4. Attendez la fin sans interrompre la commande. Si FFmpeg demande de remplacer un fichier, répondez `n` et choisissez un autre nom. Lisez la copie et vérifiez l’image, la durée et le son. Certaines pistes, sous-titres ou métadonnées peuvent ne pas être conservés ; vérifiez ceux qui vous sont utiles.
5. Importez la copie dans **Diffusion** et testez-la sur le panneau avec les autres contenus. Le son reste coupé par défaut dans l’application.

Sur le panneau de test, une courte séquence synthétique 4K convertie avec ces paramètres a été nettement plus fluide que l’original 4K. Ce résultat ne garantit pas la fluidité de toutes les vidéos : si nécessaire, essayez une résolution ou un débit plus faibles, ou un boîtier plus puissant. Une conversion vers 1080p ne permet pas de conserver une sortie 4K native.
