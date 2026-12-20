# Jeu de données FICTIF de volumétrie (recette de performance, phase 8). Exécuté par « odoo shell ».
# Ne jamais lancer en production : le script refuse si ENVIRONMENT=prod et exige PERF_CONFIRM=oui.
#   SCALE=1 : ~10 M€ de CA par an sur 3 ans (≈ 1 000 affaires, 20 000 déclarations, 60 000 lignes de temps).
# Sur une instance jetable (jamais la production), Odoo arrêté :
#   docker compose --env-file .env -f docker/docker-compose.yml run --rm -T -e PERF_CONFIRM=oui -e SCALE=1 \
#     odoo odoo shell -d telecom_erp --no-http < scripts/perf/generate_volume.py
#   (puis de même avec scripts/perf/measure.py)
import os
import random
import time
from datetime import date, timedelta

from odoo import Command

if os.environ.get('ENVIRONMENT') == 'prod' or os.environ.get('PERF_CONFIRM') != 'oui':
    raise SystemExit('Refusé : volumétrie fictive réservée aux instances de test (PERF_CONFIRM=oui, hors prod).')

SCALE = float(os.environ.get('SCALE', '1'))
random.seed(2027)
env = env  # noqa: F821,PLW0127 (fourni par odoo shell)
start_all = time.time()


def step(label, started):
    env.cr.commit()
    print(f'{label} : {time.time() - started:.0f} s', flush=True)
    return time.time()


def n(value):
    return max(1, int(value * SCALE))


t = time.time()
company = env.company
if not company.chart_template:
    env['account.chart.template'].try_loading('fr', company, install_demo=False)
Agency = env['telecom.agency']
agencies = Agency.create([{'name': f'Agence fictive {k}', 'code': f'AF{k}'} for k in 'ABC'])
centers = env['telecom.cost.center'].create([
    {'name': f'{metier} {agency.code}', 'code': f'{agency.code}-{metier[:3].upper()}', 'agency_id': agency.id}
    for agency in agencies for metier in ('Fibre', 'Mobile')])
env.user.write({'telecom_agency_ids': [Command.set(agencies.ids)]})
Partner = env['res.partner']
clients = Partner.create([{'name': f'Client fictif {i:02d}', 'is_company': True} for i in range(n(20))])
operators = Partner.create([{'name': f'Opérateur fictif {i}', 'is_company': True, 'telecom_is_operator': True,
                             'telecom_operator_code': f'OPF{i}'} for i in range(3)])
subcontractors = Partner.create([{'name': f'Sous-traitant fictif {i:02d}', 'is_company': True,
                                  'telecom_is_subcontractor': True} for i in range(n(15))])
suppliers = Partner.create([{'name': f'Fournisseur fictif {i:02d}', 'is_company': True} for i in range(n(10))])
services = env['telecom.service'].create([{'code': f'PRS-{i:03d}', 'name': f'Prestation fictive {i:03d}'}
                                          for i in range(40)])
price_lists = env['telecom.price.list']
for client in clients:
    price_list = price_lists.create({
        'name': f'BPU {client.name}', 'partner_id': client.id, 'date_start': date(2024, 1, 1),
        'line_ids': [Command.create({'service_id': svc.id, 'price_unit': random.choice([45, 80, 120, 250, 600, 1500])})
                     for svc in services]})
    price_list.action_activate()
Employee = env['hr.employee']
employees = Employee.create([{'name': f'Technicien fictif {i:03d}', 'agency_id': agencies[i % 3].id}
                             for i in range(max(6, n(60)))])
env['telecom.employee.cost'].create([{'employee_id': e.id, 'hourly_cost': random.choice([32, 36, 40, 45]),
                                      'date_start': date(2024, 1, 1)} for e in employees])
activity = env['telecom.activity'].create({'name': 'Travaux (volumétrie)', 'code': 'T-PERF'})
po_product = env['product.product'].create({'name': 'Sous-traitance (volumétrie)', 'type': 'service',
                                            'purchase_ok': True})
t = step('référentiels', t)

affairs_count = n(1000)
first_day = date(2024, 1, 1)
for chunk_start in range(0, affairs_count, 50):
    batch = range(chunk_start, min(chunk_start + 50, affairs_count))
    affairs = env['project.project'].create([{
        'name': f'Affaire fictive {i:04d}', 'telecom_affair_type': 'client',
        'partner_id': clients[i % len(clients)].id, 'telecom_operator_id': operators[i % 3].id,
        'agency_id': agencies[i % 3].id, 'cost_center_id': centers[(i % 3) * 2 + i % 2].id,
    } for i in batch])
    for affair in affairs:
        lines = random.sample(services, 3)
        order = env['sale.order'].create({
            'partner_id': affair.partner_id.id, 'project_id': affair.id,
            'order_line': [Command.create({'product_id': svc.product_id.id, 'product_uom_qty': random.randint(20, 60)})
                           for svc in lines]})
        order.action_confirm()
        amount = order.amount_untaxed
        env['telecom.project.budget.line'].create([
            {'project_id': affair.id, 'nature': 'labor', 'initial_amount': round(amount * 0.45)},
            {'project_id': affair.id, 'nature': 'subcontracting', 'initial_amount': round(amount * 0.30)}])
        affair.action_telecom_start()
        sites = env['telecom.project.site'].create([{'project_id': affair.id, 'code': f'S{k}', 'name': f'Site {k}'}
                                                    for k in range(2)])
        team_employees = employees.filtered(lambda e, a=affair: e.agency_id == a.agency_id)
        tasks = env['project.task'].create([{
            'name': f'Intervention {site.code}', 'project_id': affair.id, 'telecom_site_id': site.id,
            'telecom_technician_id': random.choice(team_employees).id} for site in sites])
        day0 = first_day + timedelta(days=random.randint(0, 1000))
        productions = env['telecom.production'].create([{
            'project_id': affair.id, 'task_id': tasks[k % 2].id, 'order_id': order.id,
            'date': day0 + timedelta(days=7 * k),
            'line_ids': [Command.create({'service_id': svc.id, 'qty_declared': random.randint(1, 3)})
                         for svc in lines]} for k in range(20)])
        productions.action_declare()
        productions.action_start_review()
        for line in productions.line_ids:
            line.qty_validated = line.qty_declared
        productions.action_validate()
        productions.action_submit()
        accepted = productions[:16]
        accepted._telecom_accept(day0 + timedelta(days=150), reference='BON-FICTIF')
        billable = accepted[:12]
        billable.action_make_billable()
        timesheets = env['account.analytic.line'].create([{
            'project_id': affair.id, 'task_id': tasks[k % 2].id, 'employee_id': random.choice(team_employees).id,
            'date': day0 + timedelta(days=k), 'name': 'Travaux', 'telecom_activity_id': activity.id,
            'unit_amount': random.choice([4.0, 7.0, 8.0])} for k in range(60)])
        timesheets.action_telecom_submit()
        timesheets[:55].action_telecom_validate()
        for k in range(3):
            po = env['purchase.order'].create({
                'partner_id': random.choice(subcontractors).id, 'project_id': affair.id,
                'order_line': [Command.create({'product_id': po_product.id, 'product_qty': 1,
                                               'price_unit': round(amount * 0.08), 'tax_ids': [Command.set([])]})]})
            if k < 2:
                po.button_confirm()
        wizard = env['telecom.billing.wizard'].create({
            'project_id': affair.id, 'production_ids': [Command.set(billable[:8].ids)],
            'invoice_date': day0 + timedelta(days=160)})
        action = wizard.action_create_invoices()
        invoices = env['account.move'].browse(action.get('res_id') or action['domain'][0][2])
        invoices.action_post()
    t = step(f'affaires {min(chunk_start + 50, affairs_count)}/{affairs_count}', t)

counts = {model: env[model].search_count([]) for model in (
    'project.project', 'sale.order', 'telecom.production', 'telecom.production.line', 'account.analytic.line',
    'purchase.order', 'account.move', 'telecom.audit.log')}
print('VOLUMES', counts)
print(f'TOTAL {time.time() - start_all:.0f} s')
