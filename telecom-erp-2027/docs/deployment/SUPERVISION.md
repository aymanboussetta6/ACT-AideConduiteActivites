# Supervision et exploitation

## Contrôle de santé

`scripts/healthcheck.sh` (code retour 0 = OK, 1 = avertissement, 2 = critique) vérifie :

| Contrôle | Seuil |
|---|---|
| Conteneurs `db`, `odoo`, `nginx` démarrés | – |
| Odoo répond (`/web/health`) directement et par Nginx en HTTPS | réponse 200 en moins de 10 s |
| Espace libre du disque Docker et du dossier des sauvegardes | `HEALTH_DISK_MIN_PCT` (15 %) |
| Âge de la dernière sauvegarde | `HEALTH_BACKUP_MAX_HOURS` (26 h) |
| Connexions PostgreSQL | moins de 80 |
| Tâches planifiées d'Odoo en échec | aucune |
| Dernière photographie des marges (tâche quotidienne) | moins de 26 h |
| Validité du certificat HTTPS | `HEALTH_CERT_MIN_DAYS` (30 jours) |

À planifier toutes les 10 minutes, avec envoi d'un courriel en cas d'échec :

```
MAILTO=informatique@exemple.fr
*/10 * * * * /opt/telecom-erp-2027/scripts/healthcheck.sh > /tmp/erp-health.txt || cat /tmp/erp-health.txt
```

Ou l'intégrer à l'outil de supervision existant (Zabbix, Centreon, Nagios…) comme sonde externe.

## Journaux

* Journaux des conteneurs : rotation automatique (5 fichiers de 50 Mo par service, `docker/docker-compose.yml`).
* Consultation : `docker compose --env-file .env -f docker/docker-compose.yml logs -f --since 1h odoo`.
* Les lignes `ERROR` / `CRITICAL` d'Odoo sont à examiner ; un avertissement `iap jsonrpc … failed` sur
  `pdp.api.odoo.com` signifie seulement que le serveur n'a pas accès à Internet (taux de pénalités de retard).
* Traces métier (qui a fait quoi) : journal d'audit et journal des échanges dans Odoo (non modifiables).

## Tâches périodiques

| Fréquence | Tâche | Qui |
|---|---|---|
| Chaque nuit | `backup.sh` (planifié) et copie externe | automatique |
| Chaque jour | lecture des alertes de supervision | informatique |
| Chaque semaine | alertes du contrôle de gestion, coûts non affectés | contrôle de gestion |
| Chaque mois | `restore.sh --verify` de la dernière sauvegarde (planifié) ; mise à jour des images en préproduction puis production | informatique |
| Chaque trimestre | revue des comptes et des autorisations par agence ; restauration complète en préproduction | direction des opérations, informatique |
| Chaque année | renouvellement du certificat ; test du plan de retour arrière | informatique |

## Volumétrie et performance

Mesures de référence (jeu fictif de 1 000 affaires, voir `docs/recette/RECETTE.md` § Performance) et outils pour
les refaire : `scripts/perf/generate_volume.py` (données fictives, refusé en production) et
`scripts/perf/measure.py`. Au-delà de 30 utilisateurs simultanés : `ODOO_WORKERS` = 2 × cœurs + 1 et 16 Go de RAM.
