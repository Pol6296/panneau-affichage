# Préparation du canal de mise à jour applicative

**Travail préparatoire : aucune mise à jour de panneau n'est installable avec cet outil.** La recherche GitHub, la vérification sur le panneau, l'activation, la reprise et la première installation du canal restent à développer et à tester sur Debian avant publication d'une version utilisable.

`build_application_bundle.py` fabrique une archive non compressée `application.tar` à partir d'une liste fermée de fichiers applicatifs du dépôt. Les configurations et les données de `/etc` et `/var/lib` ne sont pas incluses. Dans un répertoire de travail vide, depuis la racine du dépôt :

```sh
mkdir -p /tmp/panneau-lot
python3 build_application_bundle.py . /tmp/panneau-lot/application.tar
```

La commande refuse d'écraser une archive existante. L'archive peut être signée et vérifiée avec `release.py`, selon la procédure existante du README. La signature n'établit pas à elle seule que le contenu peut être déployé sans risque. Ne pas utiliser cette archive pour remplacer manuellement une installation.

Points à traiter avant toute activation : clé publique de confiance provisionnée indépendamment ; état anti-rejeu protégé ; adaptation des personnalisations intégrées à `static/index.html` et du logo ; conservation des données et réglages ; déploiement, reprise après interruption, vérification des services et retour arrière ; procédure d'amorçage pour les panneaux `0.1.0-rc3` ; tests sur Debian et qualification matérielle. Aucun secret de signature ne doit être commité.
