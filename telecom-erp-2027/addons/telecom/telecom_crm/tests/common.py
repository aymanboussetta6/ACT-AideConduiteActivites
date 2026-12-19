from datetime import date

from odoo.tests import TransactionCase, new_test_user


class TelecomCrmCase(TransactionCase):
    """Référentiel fictif : un client intégrateur, un opérateur, trois prestations, un BPU actif."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Partner = cls.env['res.partner']
        cls.operator = Partner.create({'name': 'Opérateur Alpha', 'is_company': True,
                                       'telecom_is_operator': True, 'telecom_operator_code': 'alp'})
        cls.client = Partner.create({'name': 'Intégrateur Test', 'is_company': True})
        cls.client_contact = Partner.create({'name': 'Acheteur Test', 'parent_id': cls.client.id})
        cls.other_client = Partner.create({'name': 'Autre client', 'is_company': True})

        Service = cls.env['telecom.service']
        cls.unit = cls.env.ref('uom.product_uom_unit')
        cls.meter = cls.env.ref('uom.product_uom_meter')
        cls.svc_connection = Service.create({'code': 'racc-ftth', 'name': 'Raccordement FTTH'})
        cls.svc_cable = Service.create({'code': 'CABLE-CONDUITE', 'name': 'Pose de câble en conduite',
                                        'uom_id': cls.meter.id})
        cls.svc_study = Service.create({'code': 'ETUDE', 'name': "Étude d'implantation"})

        cls.bpu = cls.env['telecom.price.list'].create({
            'name': 'BPU Intégrateur 2027',
            'partner_id': cls.client.id,
            'operator_id': cls.operator.id,
            'contract_ref': 'CT-001',
            'date_start': date(2027, 1, 1),
            'line_ids': [
                (0, 0, {'service_id': cls.svc_connection.id, 'external_code': 'A01', 'price_unit': 150.0}),
                (0, 0, {'service_id': cls.svc_cable.id, 'external_code': 'B12', 'price_unit': 2.5}),
            ],
        })
        cls.bpu.action_activate()

        cls.user_tech = new_test_user(cls.env, login='tech_crm', name='Technicien',
                                      groups='telecom_core.group_telecom_user')
        cls.user_pm = new_test_user(cls.env, login='ra_crm', name="Responsable d'affaires",
                                    groups='telecom_core.group_telecom_project_manager')
        cls.user_director = new_test_user(cls.env, login='dir_crm', name='Directeur des opérations',
                                          groups='telecom_core.group_telecom_operations_director')
