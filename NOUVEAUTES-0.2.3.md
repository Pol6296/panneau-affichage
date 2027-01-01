# Panneau 0.2.3-rc1

L’image 0.2.3-rc1 initialise directement le canal applicatif. Après le premier démarrage, vérifiez la version dans **Dépannage → Mises à jour de l’application**. Les panneaux déjà équipés continuent de recevoir les lots signés depuis cette même rubrique. Pour les anciennes installations sans reprise HTTPS automatique, suivez le [guide de réparation](MISE-A-JOUR-APPLICATION.md#rétablir-https-après-un-ancien-amorçage).

L’ISO cible Debian 13 **x86-64**. Le filtre de l’installateur accepte les disques internes SATA, VirtIO et NVMe reconnus. Prévoyez 4 Gio de mémoire et un disque dédié de 32 Gio pour l’essai. La détection utilise les sorties DRM disponibles, par exemple HDMI, DisplayPort ou eDP. La mise en veille utilise le signal X11/DPMS. Elle dépend aussi de l’écran connecté. Le réseau de gestion utilise une adresse IPv4 privée. Validez le pilote, le micrologiciel, le réseau et la sortie vidéo sur chaque nouveau modèle. ARM, les systèmes 32 bits et Secure Boot nécessitent une qualification distincte.

L’assistant a reconnu un disque ATA avec la carte réseau émulée e1000 en mode BIOS, un disque NVMe en UEFI sur Q35 et un disque VirtIO en UEFI. Ces essais couvrent des contrôleurs virtuels. Pour qualifier un nouveau boîtier, vérifiez aussi la reprise de l’affichage après un redémarrage, la veille et le réveil de l’écran ainsi que la fluidité de vos fichiers vidéo. Le Wi-Fi WPA2 dépend du pilote et du micrologiciel disponibles dans Debian. Le parcours de référence utilise Ethernet.

Dans **Diffusion**, recherchez un contenu par son nom. Les médias indiquent leur taille lorsqu’elle est disponible. L’action **Retirer** supprime l’entrée de diffusion et conserve le fichier. L’éditeur d’un média accepte des jours de début ainsi que des dates inclusives. Une plage du lundi qui se termine le mardi matin reste rattachée au lundi. Le planning général conserve la priorité sur le signal de l’écran et les plages suivent l’heure locale du panneau. En cas d’interruption de l’import, cliquez sur **Reprendre** dans la même page. **Annuler le transfert** agit à la fin du fragment en cours.

Pour une source vidéo exigeante, utilisez `python tools/prepare_video.py original.mp4 panneau.mp4 --height 1080` sur un poste équipé de FFmpeg. Le réglage `--height 720` est également disponible. FFmpeg affiche la progression et le script publie la copie uniquement après une conversion réussie. Testez le résultat avant une diffusion publique.

Pour déléguer la gestion des médias, utilisez en console Linux administrateur `sudo python3 tools/operator_account.py --account diffusion`. Le compte de diffusion peut organiser les contenus existants, importer et modifier les médias. La maintenance, le réseau et la console restent réservés au compte administrateur. `--remove` retire le compte de diffusion et révoque ses sessions à la prochaine requête.

Pour une sauvegarde cohérente, suspendez les écritures en arrêtant le service web pendant une fenêtre de maintenance, puis relancez-le. Le script chiffre les médias, l’état, le planning, l’historique et les comptes. Le certificat, le VPN et les autres réglages du système relèvent de la [sauvegarde système](ADMIN.md#sauvegarde-avant-toute-intervention).

```sh
sudo python3 tools/content_backup.py backup /var/lib/panneau /chemin/prive/panneau.enc
sudo python3 tools/content_backup.py restore /chemin/prive/panneau.enc /chemin/prive/restaure
```

Testez la restauration sur une VM, dans un répertoire parent accessible uniquement à l’administrateur. Le dossier cible doit être neuf. Conservez la phrase hors du dépôt et séparément de l’archive. Avant une remise en place réelle, vérifiez les données restaurées et appliquez les propriétaires et modes de la machine cible, conformément au guide d’administration.
