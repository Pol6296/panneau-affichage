# Guide d’administration et de maintenance

## Exploitation locale

Le compte web donne accès à la diffusion, au réseau privé virtuel, à la console, au planning et aux fonctions de dépannage. Il doit être réservé aux administrateurs de confiance. Le compte Linux est distinct. Vérifier la clé du serveur et celle de l’administrateur avant d’ouvrir l’accès distant.

Pour la mise en service, relever le numéro de série, la version de Debian, la version du noyau, les adresses et l’empreinte du certificat sur la console locale.

```sh
cat /etc/panneau/serial /etc/debian_version
uname -r
ip -br address
cat /run/panneau-address
sudo openssl x509 -in /etc/panneau/tls.crt -noout -fingerprint -sha256
sudo systemctl --failed
sudo systemctl is-active NetworkManager nftables lightdm panneau-network panneau-web panneau-nginx panneau-vnc panneau-remote
sudo ss -lnt
sudo nft list ruleset
timedatectl
```

Le VPN doit rester inactif en l’absence de profil. Les ports 8089 et 9222 doivent rester locaux. Le serveur graphique n’expose aucun port de partage d’écran sur le réseau. Contrôler le refus de l’accès au panneau depuis un autre sous-réseau. L’activation de SSH exige une clé publique. Vérifier que l’accès root et l’authentification par mot de passe sont refusés.

## Données, affichage et assistance

Dans Diffusion, tester séparément chaque contenu puis la rotation. Pour Grafana, créer un compte de lecture seule distinct par site. Ne jamais intégrer les jetons aux adresses. Préférer un profil VPN à routes restreintes et interdire l’accès au réseau de gestion depuis le tunnel. Les identifiants OpenVPN restent accessibles à un administrateur local privilégié.

Le planning utilise l’heure locale du boîtier. Vérifier le fuseau et la synchronisation horaire. Une mise en veille de la sortie vidéo ne prouve pas l’extinction de l’écran. Relever les capacités dans /etc/panneau/capabilities.json. Vérifier expérimentalement le réveil réseau après arrêt. La détection seule n’active pas le réveil. Utiliser uniquement des écrans et adaptateurs qualifiés.

Pour un incident, recueillir l’heure, le numéro de version, le modèle, la capacité libre et les services défaillants. Examiner localement les journaux avec `sudo journalctl -b -u panneau-web -u panneau-network -u panneau-nginx --no-pager -n 100`. Retirer les noms des clients, adresses, URL, jetons et identifiants avant partage. Ne jamais joindre le répertoire du navigateur, les profils VPN ou les clés privées.

## Sauvegarde avant toute intervention

Aucun changement n’a été effectué sur la machine de référence pour fabriquer le support. Les anciennes copies de fichiers web ne couvrent pas le disque complet. Avant toute future intervention sur la production, organiser une fenêtre d’arrêt et conserver le disque d’origine déconnecté. Réaliser une image complète vérifiée sur un volume chiffré hors ligne et une copie des données à l’arrêt des services. Tester la restauration sur un disque de rechange isolé avant de toucher à l’original. Si le test échoue, interrompre l’intervention.

Inclure le code installé, les services, les configurations réseau, /etc/panneau, /etc/panneau-vpn, /var/lib/panneau et les secrets nécessaires au même équipement. Sauvegarder la base de mesures à l’arrêt ou par sauvegarde transactionnelle. Conserver les clés de déchiffrement séparément. Ne jamais utiliser cette sauvegarde pour créer un autre client. Pour revenir en arrière, isoler la machine de remplacement, remettre le disque initial, rétablir les réglages de démarrage et vérifier réseau, certificat, accès web, lecture, VPN et planning avant remise en service. Ne pas démarrer deux copies de la même identité sur le réseau.

## Mises à jour et reprise

Dans Dépannage, rechercher les mises à jour du système. Examiner la liste, effectuer la sauvegarde, confirmer pendant une fenêtre de maintenance, suivre les étapes puis contrôler l’état du boîtier après redémarrage manuel. Vérifier `sudo dpkg --audit` et les services. En cas d’échec, consulter les journaux de panneau-updates@check et panneau-updates@install. Si le nouveau noyau ne démarre pas, essayer l’ancien depuis le menu d’amorçage. Restaurer la sauvegarde complète si nécessaire. Pour l’application, suivez le [guide des mises à jour](MISE-A-JOUR-APPLICATION.md). Le canal reste une version candidate réservée aux essais.

Il n’existe pas encore de bouton de retour usine validé. Pour un équipement de test, révoquer les comptes, certificats et profils distants puis effacer le disque selon la procédure approuvée et réinstaller sur un support vierge. Le repartitionnement seul ne garantit pas la destruction des données sur un disque à mémoire flash. Pour un échange matériel, recréer les identités avant de réimporter les données autorisées.
