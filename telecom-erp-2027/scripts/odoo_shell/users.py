# Exécuté par « odoo shell » depuis deployment.sh : crée ou complète les comptes listés dans config/users.csv.
# Le fichier (nominatif, jamais versionné) est transmis encodé dans USERS_B64, ajouté en tête du script.
#   Colonnes (séparateur ;) : Nom;Courriel;Profil;Agences;Agence par défaut
#   Profils : technicien, responsable_affaires, directeur_operations, controle_gestion, direction, administrateur
#   Agences : codes séparés par des virgules (inutile pour direction et administrateur, qui voient tout).
# Idempotent : un compte existant (même courriel) reçoit le profil et les agences du fichier ; rien n'est retiré.
import base64
import csv
import io

from odoo import Command

env = env  # noqa: F821,PLW0127 (fourni par odoo shell)
PROFILES = {
    'technicien': ['telecom_core.group_telecom_user'],
    'responsable_affaires': ['telecom_core.group_telecom_project_manager'],
    'directeur_operations': ['telecom_core.group_telecom_operations_director'],
    'controle_gestion': ['telecom_core.group_telecom_finance'],
    'direction': ['telecom_core.group_telecom_management'],
    'administrateur': ['telecom_core.group_telecom_admin', 'base.group_system'],
}
content = base64.b64decode(USERS_B64).decode('utf-8-sig')  # noqa: F821 (ajouté par deployment.sh)
rows = [row for row in csv.DictReader(io.StringIO(content), delimiter=';') if (row.get('Courriel') or '').strip()]
Users = env['res.users'].with_context(active_test=False, no_reset_password=True)
Agency = env['telecom.agency']
errors = 0
for row in rows:
    name, login = row['Nom'].strip(), row['Courriel'].strip().lower()
    profile = (row.get('Profil') or '').strip().lower()
    if profile not in PROFILES:
        print(f"✘ {login} : profil « {profile} » inconnu ({', '.join(PROFILES)})")
        errors += 1
        continue
    codes = [c.strip().upper() for c in (row.get('Agences') or '').split(',') if c.strip()]
    agencies = Agency.search([('code', 'in', codes)])
    if len(agencies) != len(codes):
        print(f"⚠ {login} : agence(s) inconnue(s) {sorted(set(codes) - set(agencies.mapped('code')))} "
              "– créer les agences puis relancer")
    default_code = (row.get('Agence par défaut') or '').strip().upper()
    default = agencies.filtered(lambda a, c=default_code: a.code == c)[:1] or agencies[:1]
    groups = [env.ref(xmlid) for xmlid in PROFILES[profile]]
    values = {
        'group_ids': [Command.link(group.id) for group in groups],
        'telecom_agency_ids': [Command.link(agency.id) for agency in agencies],
        'telecom_agency_id': default.id or False,
    }
    user = Users.search([('login', '=', login)], limit=1)
    if user:
        user.write(dict(values, active=True))
        print(f"✔ {login} : compte mis à jour (profil {profile})")
    else:
        user = Users.create(dict(values, name=name, login=login, email=login, lang='fr_FR', tz='Europe/Paris'))
        print(f"✔ {login} : compte créé (profil {profile})")
        try:
            user.with_context(create_user=True).action_reset_password()
            print("   invitation par courriel préparée (envoyée si le serveur de courriel sortant est configuré)")
        except Exception as error:  # noqa: BLE001 – sans courriel sortant, le mot de passe est donné par l'administrateur
            print(f"   invitation non envoyée ({error}) : définir le mot de passe dans Paramètres › Utilisateurs")
env.cr.commit()
print(f"Comptes traités : {len(rows)}, erreurs : {errors}")
