# Modules Odoo spécifiques

Déposer ici les modules développés pour l'entreprise (un dossier par module, avec son `__manifest__.py`).
Ce dossier est monté dans le conteneur (`/mnt/extra-addons`). Après ajout ou mise à jour d'un module :

    docker compose run --rm odoo odoo -d <NOM_BASE> -i <module> --stop-after-init   # installation
    docker compose run --rm odoo odoo -d <NOM_BASE> -u <module> --stop-after-init   # mise à jour
    docker compose restart odoo
