# Exécuté par installer.sh dans « odoo shell » après l'installation des modules.
# Vérifie le plan comptable français et active la comptabilité analytique (contrôle de gestion).
import os

societe = env.company
if "account.chart.template" in env and os.environ.get("PAYS", "fr").lower() == "fr":
    if societe.chart_template != "fr":
        env["account.chart.template"].try_loading("fr", societe, install_demo=False)
    print(f"Plan comptable : {societe.chart_template}")

groupe_analytique = env.ref("analytic.group_analytic_accounting", raise_if_not_found=False)
if groupe_analytique:
    env.ref("base.group_user").write({"implied_ids": [(4, groupe_analytique.id)]})
    print("Comptabilité analytique activée")

# Feuilles de temps saisies en heures.
if "project_time_mode_id" in societe._fields:
    societe.project_time_mode_id = env.ref("uom.product_uom_hour")
env.cr.commit()
