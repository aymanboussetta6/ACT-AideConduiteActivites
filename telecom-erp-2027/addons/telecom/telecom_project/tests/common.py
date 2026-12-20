from datetime import date, datetime

from odoo.addons.telecom_agency.tests.common import TelecomAgencyCase
from odoo.tests import new_test_user


class TelecomProjectCase(TelecomAgencyCase):
    """Organisation fictive de telecom_agency + client, opérateur, prestations, BPU, techniciens."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Partner = cls.env['res.partner']
        cls.operator = Partner.create({'name': 'Opérateur Alpha', 'is_company': True,
                                       'telecom_is_operator': True, 'telecom_operator_code': 'ALP'})
        cls.client = Partner.create({'name': 'Intégrateur Test', 'is_company': True})
        cls.client_contact = Partner.create({'name': 'Acheteur Test', 'parent_id': cls.client.id})
        cls.other_client = Partner.create({'name': 'Autre client', 'is_company': True})

        cls.service = cls.env['telecom.service'].create({'code': 'RACC', 'name': 'Raccordement'})
        cls.product = cls.service.product_id
        cls.bpu = cls.env['telecom.price.list'].create({
            'name': 'BPU Intégrateur',
            'partner_id': cls.client.id,
            'operator_id': cls.operator.id,
            'date_start': date(2020, 1, 1),
            'line_ids': [(0, 0, {'service_id': cls.service.id, 'price_unit': 1000.0})],
        })
        cls.bpu.action_activate()

        Employee = cls.env['hr.employee']
        cls.tech_employee = Employee.create({'name': 'Technicien Un', 'agency_id': cls.mrs.id})
        cls.tech_employee_2 = Employee.create({'name': 'Technicien Deux', 'agency_id': cls.mrs.id})
        cls.team = cls.env['telecom.team'].create({
            'name': 'Équipe fibre 1', 'agency_id': cls.mrs.id,
            'leader_id': cls.tech_employee.id,
            'member_ids': [(6, 0, (cls.tech_employee | cls.tech_employee_2).ids)],
        })

        cls.user_pm_mrs = new_test_user(
            cls.env, login='ra_mrs', name="Responsable d'affaires Marseille",
            groups='telecom_core.group_telecom_project_manager',
            telecom_agency_ids=[(6, 0, cls.mrs.ids)], telecom_agency_id=cls.mrs.id)

    @classmethod
    def create_affair(cls, name='Affaire test', agency=None, cost_center=None, **values):
        agency = agency or cls.mrs
        vals = {
            'name': name,
            'telecom_affair_type': 'client',
            'partner_id': cls.client.id,
            'telecom_operator_id': cls.operator.id,
            'agency_id': agency.id,
            'cost_center_id': (cost_center or agency.cost_center_ids[:1]).id,
        }
        vals.update(values)
        return cls.env['project.project'].create(vals)

    @classmethod
    def create_order(cls, affair, qty=1.0, partner=None, **values):
        vals = {
            'partner_id': (partner or cls.client_contact).id,
            'project_id': affair.id if affair else False,
            'date_order': datetime(2027, 3, 1, 9, 0),
            'order_line': [(0, 0, {'product_id': cls.product.id, 'product_uom_qty': qty})],
        }
        vals.update(values)
        return cls.env['sale.order'].create(vals)
