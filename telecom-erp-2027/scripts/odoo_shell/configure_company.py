# Exécuté par « odoo shell » à la création de la base : société, langue, fuseau, administrateur.
# Variables lues dans l'environnement (fichier .env).
import os

company = env.ref('base.main_company')  # noqa: F821 (env fourni par odoo shell)
company.write({
    'name': os.environ['COMPANY_NAME'],
    'country_id': env.ref(f"base.{os.environ.get('COMPANY_COUNTRY', 'fr').lower()}").id,  # noqa: F821
})
admin = env.ref('base.user_admin')  # noqa: F821
admin.write({
    'login': os.environ.get('ADMIN_LOGIN', 'admin'),
    'password': os.environ['ADMIN_PASSWORD'],
    'lang': os.environ.get('LANGUAGE', 'fr_FR'),
    'tz': os.environ.get('TIMEZONE', 'Europe/Paris'),
})
env['res.lang']._activate_lang(os.environ.get('LANGUAGE', 'fr_FR'))  # noqa: F821
env['ir.default'].set('res.partner', 'lang', os.environ.get('LANGUAGE', 'fr_FR'))  # noqa: F821
env.cr.commit()  # noqa: F821
print(f"Société « {company.name} » et administrateur « {admin.login} » configurés.")
