# Installation • édition d’évaluation interne

Cette procédure est destinée au technicien du pilote. Ne pas utiliser sur un poste en service. Les essais physiques et la recette sont documentés dans TESTS.md.

## Préparer le matériel

Utiliser une machine virtuelle isolée avec 4 Gio de mémoire, deux processeurs virtuels, une carte Ethernet virtuelle et un seul disque vierge de 32 Go. Prévoir un écran et un clavier français. Le micrologiciel doit accepter un support de démarrage classique ou UEFI. Le démarrage sécurisé n’est pas validé. Ne désactivez aucune règle de sécurité du client pour contourner ce point.

Pour un essai matériel après validation par le responsable du pilote, prendre une clé USB de 8 Go minimum. Copier l’image sur la clé en mode image disque avec l’outil approuvé de l’entreprise. La clé sera effacée. Copier simplement le fichier ISO sur une partition ne suffit pas. Débrancher les disques non concernés.

Sous Windows, comparer le résultat avec la référence obtenue par un canal fiable.

```powershell
Get-FileHash .\panneau-0.1.0-rc3-amd64.iso -Algorithm SHA256
```

Sous Linux, placer les deux fichiers dans le même dossier puis exécuter `sha256sum -c panneau-0.1.0-rc3-amd64.iso.sha256`. Une différence impose de s’arrêter.

## Installer

1. Démarrer sur le lecteur virtuel ou sur la clé. Choisir l’installation locale. Le menu de maintenance ouvre Debian Live.
2. Repérer le disque en comparant modèle, numéro de série et capacité. Saisir son chemin complet. En cas de doute, couper la machine avant la confirmation.
3. Choisir un nom unique, la langue du système et le fuseau. L’interface de gestion reste en français.
4. Sélectionner la carte reliée au réseau de gestion. En mode DHCP, le serveur du réseau attribue automatiquement l’adresse. En mode fixe, fournir une adresse IPv4 privée libre, son masque, la passerelle et les adresses des serveurs de noms (DNS). Privilégier Ethernet pour le premier essai.
5. Créer le compte Linux puis le compte web. Utiliser deux mots de passe différents d’au moins 14 caractères. Conserver ces informations dans le coffre de l’entreprise. L’accès distant sécurisé SSH est désactivé par défaut. Si nécessaire, fournir uniquement la clé publique Ed25519.
6. Relire le modèle et la capacité du disque. **La confirmation efface l’intégralité du disque choisi.** Saisir exactement la formule affichée si le disque est bien dédié à cet usage. Toute autre réponse annule.
7. Attendre la fin. Lorsque le message « Please remove the live-medium » apparaît, retirer la clé ou déconnecter le lecteur virtuel. Appuyer sur Entrée si la machine attend. Si elle redémarre directement, sélectionner le disque interne. Ne pas relancer l’installation si le menu revient.

## Première connexion

Le boîtier doit annoncer l’adresse locale sur l’écran. Depuis un poste du même sous-réseau, ouvrir l’adresse complète avec le port 8443. Vérifier l’empreinte du certificat auprès du technicien avant de lui faire confiance. Se connecter avec le compte web. Sélectionner une première source, enregistrer le contenu dans Diffusion puis appliquer l’affichage. Commencer par une image locale pour écarter un problème d’accès réseau.

Si l’adresse n’apparaît pas, vérifier le câble et l’attribution d’une adresse privée. Si le navigateur est inaccessible, contrôler le sous-réseau et le certificat. Ne pas ouvrir le port sur Internet. En cas d’échec de l’installation, relever l’étape et le message sans photographier les mots de passe. Conserver le disque virtuel pour diagnostic.
