# Exécuté par creer_cle_api.sh dans « odoo shell ».
# Crée (ou met à jour) un utilisateur technique pour les applications et génère une clé API.
# La clé n'est affichée qu'une fois : Odoo n'en garde qu'une empreinte.
import datetime
import os

login = os.environ["API_LOGIN"]
nom = os.environ.get("API_NOM", "API applications")
duree = int(os.environ.get("API_DUREE_JOURS", "365"))

# Droits : projets (création des projets de site), toutes les feuilles de temps (lecture et pointage
# pour tous les employés), employés (coût horaire). Ajuster selon les besoins de chaque application.
groupes = ["base.group_user", "project.group_project_manager", "hr_timesheet.group_hr_timesheet_approver",
           "hr.group_hr_user"]
groupes += [g for g in os.environ.get("API_GROUPES_SUPPLEMENTAIRES", "").split(",") if g]
ids = [env.ref(g).id for g in groupes if env.ref(g, raise_if_not_found=False)]
champ_groupes = "group_ids" if "group_ids" in env["res.users"]._fields else "groups_id"

Users = env["res.users"].with_context(no_reset_password=True)
utilisateur = Users.search([("login", "=", login)], limit=1)
if not utilisateur:
    utilisateur = Users.create({"name": nom, "login": login, "email": login,
                                "lang": os.environ.get("LANGUE", "fr_FR"), "tz": os.environ.get("FUSEAU", "Europe/Paris")})
utilisateur.write({champ_groupes: [(6, 0, ids)]})

expiration = datetime.datetime.now() + datetime.timedelta(days=duree)
cle = env["res.users.apikeys"].with_user(utilisateur).sudo()._generate(None, os.environ.get("API_NOM_CLE", "applications"),
                                                                         expiration)
env.cr.commit()
print(f"UTILISATEUR_API={utilisateur.login}")
print(f"EXPIRATION={expiration:%d/%m/%Y}")
print(f"CLE_API={cle}")
