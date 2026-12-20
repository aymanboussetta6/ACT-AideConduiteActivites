# Mise en ligne sur erp.pj-telecom.com

Décision D24 (20/12/2026) : l'ERP est hébergé chez un fournisseur et accessible depuis Internet, au lieu du
serveur interne avec VPN prévu au cahier des charges. Ce guide complète `DEPLOYMENT.md` et `SECURITE.md`.

Ne jamais transmettre de mot de passe, de clé SSH ou de clé d'API par le chat, par courriel ou dans GitHub :
ils restent sur le serveur (fichier `.env`) ou dans le gestionnaire de mots de passe de l'entreprise.

## 1. Commander le serveur (console de l'hébergeur)

| Élément | Choix |
|---|---|
| Hébergeur | fournisseur français ou européen (données en UE, RGPD) |
| Offre | serveur virtuel : 4 vCPU, 8 Go de RAM, 100 Go SSD (16 Go de RAM au-delà de 30 utilisateurs simultanés) |
| Système | Ubuntu Server 24.04 LTS |
| Accès | **clé SSH** (déposée à la commande ; pas de mot de passe root) |
| Sauvegarde de l'hébergeur | activer les instantanés automatiques si l'offre les propose (en plus de `backup.sh`) |

Noter l'**adresse IP publique** (IPv4, et IPv6 si fournie).

## 2. Faire pointer le nom de domaine (gestionnaire du domaine pj-telecom.com)

Zone DNS de `pj-telecom.com` :

| Type | Nom | Valeur | TTL |
|---|---|---|---|
| A | `erp` | adresse IPv4 du serveur | 3600 |
| AAAA | `erp` | adresse IPv6 du serveur (si fournie) | 3600 |

Vérifier (quelques minutes à quelques heures) : `nslookup erp.pj-telecom.com` renvoie l'adresse du serveur.
Le nom s'écrit en minuscules (`erp.pj-telecom.com`) : la casse n'a pas d'importance pour les navigateurs.

## 3. Préparer le serveur (une fois, en SSH)

```bash
sudo apt update && sudo apt -y full-upgrade
sudo apt -y install ca-certificates curl git openssl ufw unattended-upgrades
# Docker (dépôt officiel) :
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"            # se déconnecter / reconnecter ensuite
# Pare-feu : SSH, HTTP (validation du certificat et redirection), HTTPS.
sudo ufw allow OpenSSH && sudo ufw allow 80/tcp && sudo ufw allow 443/tcp && sudo ufw --force enable
# Mises à jour de sécurité automatiques :
sudo dpkg-reconfigure -f noninteractive unattended-upgrades
# SSH : connexion par clé uniquement.
sudo sed -i 's/^#\?PasswordAuthentication .*/PasswordAuthentication no/' /etc/ssh/sshd_config && sudo systemctl reload ssh
```

Docker publie ses ports en contournant `ufw` : c'est pourquoi Odoo n'écoute que sur `127.0.0.1` et PostgreSQL
n'est pas publié ; seuls 80 et 443 (Nginx) sont exposés.

## 4. Installer l'ERP

```bash
sudo mkdir -p /opt/telecom-erp-2027 && sudo chown "$USER" /opt/telecom-erp-2027
git clone <adresse du dépôt privé telecom-erp-2027> /opt/telecom-erp-2027 && cd /opt/telecom-erp-2027
scripts/deployment.sh          # crée .env puis s'arrête
nano .env
```

Dans `.env` :

| Variable | Valeur |
|---|---|
| `ENVIRONMENT` / `COMPOSE_PROJECT_NAME` | `prod` / `telecom-erp-prod` |
| `SERVER_NAME` | `erp.pj-telecom.com` |
| `CERT_MODE` | `letsencrypt` |
| `LETSENCRYPT_EMAIL` | adresse qui recevra les alertes d'expiration du certificat |
| `ACCESS_ALLOW` | vide (ouvert à Internet) ou adresses des bureaux / du VPN, ex. `203.0.113.10/32,198.51.100.0/24` |
| `TOTP_POLICY` | `employee_required` dès que le courriel sortant fonctionne (D23) |
| `ADMIN_LOGIN` | compte technique distinct des comptes nominatifs (ex. `admin-erp`) |
| `BACKUP_REMOTE` | cible de la copie externe des sauvegardes |

Puis déposer les comptes (`config/users.csv`, voir `config/users.csv.example`) et lancer :

```bash
scripts/deployment.sh          # secrets, image, base, modules, comptes, démarrage, certificat Let's Encrypt
scripts/healthcheck.sh         # tout doit être « OK »
```

Premier essai possible avec l'autorité de test : `LETSENCRYPT_STAGING=1 scripts/certificate.sh` (certificat non
reconnu par les navigateurs), puis `scripts/certificate.sh` sans la variable — après avoir supprimé le certificat
de test : `docker compose --project-directory docker --env-file .env -f docker/docker-compose.yml --profile letsencrypt run --rm --entrypoint certbot certbot delete --cert-name erp.pj-telecom.com`.

## 5. Courriel sortant

Indispensable pour les invitations, la double authentification et les mots de passe oubliés.
Paramètres › Technique › Serveurs de courriel sortant (mode développeur) : serveur SMTP du fournisseur de
messagerie, port 587 (STARTTLS), compte d'envoi dédié (ex. `erp@pj-telecom.com`), bouton « Tester la connexion ».
Sur le domaine : enregistrements SPF et DKIM du fournisseur, pour que les courriels ne finissent pas en indésirables.
Ensuite : `TOTP_POLICY=employee_required` dans `.env` et `scripts/deployment.sh`.

## 6. Tâches planifiées (`crontab -e`)

```
30 2 * * *   /opt/telecom-erp-2027/scripts/backup.sh >> /var/log/telecom-erp-backup.log 2>&1
17 3 * * *   /opt/telecom-erp-2027/scripts/certificate.sh >> /var/log/telecom-erp-cert.log 2>&1
0 6 1 * *    f=$(ls -t /opt/telecom-erp-2027/backups/*.dump | head -1) && /opt/telecom-erp-2027/scripts/restore.sh --verify "$f" >> /var/log/telecom-erp-backup.log 2>&1
*/10 * * * * /opt/telecom-erp-2027/scripts/healthcheck.sh > /tmp/erp-health.txt || cat /tmp/erp-health.txt
```

(`MAILTO=` en tête de la crontab pour recevoir les alertes.)

## 7. Contrôles avant d'ouvrir aux utilisateurs

* `https://erp.pj-telecom.com` : cadenas valide (certificat Let's Encrypt), page de connexion.
* `http://erp.pj-telecom.com` redirige vers HTTPS ; `https://erp.pj-telecom.com/web/database/manager` → 403.
* Connexion avec chaque compte nominatif ; double authentification activée pour l'administrateur.
* `scripts/healthcheck.sh` sans alerte ; une sauvegarde faite et copiée hors du serveur.
