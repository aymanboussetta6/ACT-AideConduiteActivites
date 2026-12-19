# Exécuté par installer.sh dans « odoo shell » (variables env et os fournies par Odoo / l'environnement).
# Société, pays, devise, langue, fuseau horaire, identifiants administrateur, comptabilité analytique.
import os

societe = env.company
pays = env["res.country"].search([("code", "=", os.environ.get("PAYS", "fr").upper())], limit=1)
devise = env.ref("base.EUR")
devise.active = True
societe.write({"name": os.environ["NOM_SOCIETE"], "country_id": pays.id, "currency_id": devise.id})
societe.partner_id.write({"lang": os.environ.get("LANGUE", "fr_FR")})

admin = env.ref("base.user_admin")
admin.write({
    "login": os.environ["ADMIN_LOGIN"],
    "email": os.environ["ADMIN_LOGIN"],
    "password": os.environ["ADMIN_MOT_DE_PASSE"],
    "lang": os.environ.get("LANGUE", "fr_FR"),
    "tz": os.environ.get("FUSEAU", "Europe/Paris"),
})
env.cr.commit()
print(f"Société « {societe.name} » ({pays.name}, {devise.name}) ; administrateur {admin.login}")
