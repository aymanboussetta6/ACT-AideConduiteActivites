# PostgreSQL

Image officielle `postgres:16` (version minimale imposée par le cahier des charges ; `POSTGRES_VERSION` dans `.env`).
Les réglages mémoire sont passés en paramètres dans `docker/docker-compose.yml` (`PG_SHARED_BUFFERS`,
`PG_EFFECTIVE_CACHE_SIZE` dans `.env`). Les données sont dans le volume Docker `db-data`.

Ne jamais exposer le port 5432 hors du serveur : seul le conteneur Odoo accède à la base.
