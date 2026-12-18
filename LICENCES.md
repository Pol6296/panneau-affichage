# Contrôle de redistribution avant mise sur le marché

État du 18 décembre 2026. Revue technique préliminaire, sans certification juridique. Une image d’essai interne ne vaut pas autorisation de vente.

## Ce qui a été vérifié

Lecture des notices Debian disponibles sur le boîtier de référence. Un paquet peut regrouper des fichiers soumis à des licences différentes. Le tableau identifie des obligations à vérifier sur la version précise de chaque fichier livré. Il ne couvre pas à lui seul tous les fichiers, bibliothèques et micrologiciels. Conserver les notices sous /usr/share/doc et les textes communs sous /usr/share/common-licenses.

| Composants | Licences identifiées ou à contrôler | Mesure proposée |
|---|---|---|
| Linux, amorceur GRUB, Openbox, LightDM, x11vnc | Famille GNU GPL, selon version et fichiers | Préparer les sources correspondantes, modifications, scripts et textes. Examiner les informations d’installation requises selon le produit. |
| OpenVPN | GNU GPL et exceptions selon fichier | Conserver les exceptions, notices et code source correspondant. Ne pas inclure de profil client. |
| Nginx et Flask | BSD, autres licences embarquées | Conserver les notices et exclusions de garantie. Contrôler les modules intégrés. |
| Waitress | ZPL 2.1 et autres notices | Joindre les textes et conserver les mentions. |
| noVNC et websockify | MPL 2.0, GNU LGPL, BSD, licences de ressources | Examiner les fichiers modifiés et distribuer les sources nécessaires. Vérifier les polices et illustrations séparément. |
| Chromium | Licence BSD du projet et nombreuses dépendances | Garder les mentions de tiers. Examiner codecs et brevets selon les territoires. Ne pas substituer Google Chrome. |
| Inter et icônes Lucide | SIL Open Font License et ISC, mentions de tiers | Conserver les notices incluses dans l’interface et revoir les noms réservés si les polices changent. |
| Micrologiciels Debian non libres | Conditions propres à chaque fournisseur | Décider pour chaque famille si la redistribution est permise. Exclure les fichiers non autorisés et retester le matériel concerné. |

## Conditions bloquantes

La référence de chaque paquet doit inclure son nom, sa version, sa provenance, son empreinte et la licence réellement applicable. Confronter base.packages et packages.lock.json à l’inventaire final après installation. Produire un inventaire de composants lisible par machine, par exemple au format SPDX, puis archiver les sources correspondantes et la procédure de compilation. Prévoir un canal durable donnant accès aux sources. Une simple redirection vers le miroir Debian courant ne garantit pas la disponibilité de la version redistribuée.

Le nom Debian décrit la base technique. Ne pas présenter cette image modifiée comme un produit officiel Debian. Le visuel Konica Minolta a été retiré du lot générique. Avant de le remettre, obtenir un accord écrit couvrant produit, territoire, support, revendeurs et durée. Vérifier séparément la propriété du code, les engagements contractuels de l’employeur, les droits sur les médias et les contenus accessibles à distance. Grafana est consulté par navigateur, aucun serveur Grafana ni tableau client n’est inclus.

## Références

- https://www.debian.org/CD/vendors/legal
- https://www.debian.org/trademark
- https://www.debian.org/legal/licenses/
- https://wiki.debian.org/Firmware
- https://chromium.googlesource.com/chromium/src/+/main/LICENSE
- https://github.com/novnc/noVNC/blob/master/LICENSE.txt
- Notices des versions exactes à contrôler sur le système final, dans /usr/share/doc/NOM_DU_PAQUET/copyright.
