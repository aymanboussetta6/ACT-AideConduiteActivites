# Image ERP Télécom : Odoo Community 20.0 officiel + modules spécifiques.
ARG ODOO_VERSION=20.0
FROM odoo:${ODOO_VERSION}

USER root
# Dépendances Python des modules spécifiques (vide pour l'instant).
COPY docker/requirements.txt /tmp/telecom-requirements.txt
RUN if grep -qvE '^\s*(#|$)' /tmp/telecom-requirements.txt; then \
        pip3 install --no-cache-dir --break-system-packages -r /tmp/telecom-requirements.txt; \
    fi

# Modules ERP Télécom (en développement, ce dossier est remplacé par un montage du dépôt).
COPY addons/telecom /mnt/telecom-addons
RUN chown -R odoo:odoo /mnt/telecom-addons

USER odoo
