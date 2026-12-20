# Mesures de performance (phase 8), exécutées par « odoo shell » sur une instance de test chargée par
# generate_volume.py. Chaque mesure : durée et nombre de requêtes SQL, cache des enregistrements vidé.
import time

env = env  # noqa: F821,PLW0127 (fourni par odoo shell)
results = []


def measure(label, function, limit_s):
    env.invalidate_all()
    queries = env.cr.sql_log_count
    started = time.time()
    function()
    elapsed = time.time() - started
    count = env.cr.sql_log_count - queries
    status = 'OK' if elapsed <= limit_s else 'LENT'
    results.append((label, elapsed, count, limit_s, status))
    print(f'{status:4} {elapsed:7.2f} s {count:6} req. (cible {limit_s} s) {label}', flush=True)


Project = env['project.project']
affairs = Project.search([('telecom_affair_type', '!=', False)])
page = affairs[:80]
engine_fields = ['reference', 'name', 'agency_id', 'telecom_ordered_amount', 'telecom_production_accepted',
                 'telecom_invoiced', 'telecom_cost_committed', 'telecom_margin_accepted', 'telecom_alerts',
                 'telecom_margin_limits']
measure("Liste des affaires (80 lignes, indicateurs du moteur)", lambda: page.read(engine_fields), 2)
measure("Fiche d'une affaire (tous les champs)", lambda: affairs[:1].read(), 1)
measure(f"Moteur de marge, toutes les affaires ({len(affairs)})",
        lambda: env['telecom.margin.engine']._compute(affairs), 60)
measure("Photographie quotidienne des marges (tâche planifiée)",
        lambda: env['telecom.margin.snapshot']._cron_take(), 120)
measure("Tableau de bord DG : marges du jour par agence (photographies)",
        lambda: env['telecom.margin.snapshot'].formatted_read_group(
            [('is_latest', '=', True)], ['agency_id'], ['ordered:sum', 'accepted:sum', 'margin_accepted:sum']), 2)
measure("Coûts consolidés par agence et nature", lambda: env['telecom.cost.entry'].formatted_read_group(
    [], ['agency_id', 'nature'], ['amount:sum']), 3)
measure("Production par mois et agence", lambda: env['telecom.production'].formatted_read_group(
    [], ['date:month', 'agency_id'], ['amount_validated:sum']), 2)
measure("Heures par semaine et employé (rapport)", lambda: env['telecom.timesheet.week'].search_read(
    [], ['employee_id', 'week_start', 'hours'], limit=500), 3)
measure("CA facturé par mois (analyse des factures)", lambda: env['account.invoice.report'].formatted_read_group(
    [('move_type', 'in', ('out_invoice', 'out_refund'))], ['invoice_date:month'], ['price_subtotal:sum']), 2)
measure("Production à facturer (liste)", lambda: env['telecom.production'].search_read(
    [('state', '=', 'billable')], ['reference', 'project_id', 'amount_validated'], limit=80), 1)
measure("Recherche d'une affaire par référence", lambda: Project.name_search(affairs[-1].reference), 1)
env.cr.rollback()  # les mesures ne laissent rien en base (photographies comprises)
slow = [r for r in results if r[4] != 'OK']
print('RÉSULTAT', 'toutes les mesures dans les cibles' if not slow else f'{len(slow)} mesure(s) hors cible')
