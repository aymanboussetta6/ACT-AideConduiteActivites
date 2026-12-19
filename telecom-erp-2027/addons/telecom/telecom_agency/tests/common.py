from odoo.tests import TransactionCase, new_test_user


class TelecomAgencyCase(TransactionCase):
    """Organisation fictive : Direction Sud (Marseille, Nice) et Direction Est (Lyon)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Agency = cls.env['telecom.agency']
        CostCenter = cls.env['telecom.cost.center']
        cls.dir_sud = Agency.create({'name': 'Direction Sud', 'code': 'DSUD', 'kind': 'direction'})
        cls.dir_est = Agency.create({'name': 'Direction Est', 'code': 'DEST', 'kind': 'direction'})
        cls.mrs = Agency.create({'name': 'Marseille', 'code': 'mrs', 'parent_id': cls.dir_sud.id})
        cls.nce = Agency.create({'name': 'Nice', 'code': 'NCE', 'parent_id': cls.dir_sud.id})
        cls.lyo = Agency.create({'name': 'Lyon', 'code': 'LYO', 'parent_id': cls.dir_est.id})
        cls.cc_mrs_fiber = CostCenter.create({'name': 'Fibre Marseille', 'code': 'MRS-FIB', 'agency_id': cls.mrs.id})
        cls.cc_mrs_radio = CostCenter.create({'name': 'Radio Marseille', 'code': 'MRS-RAD', 'agency_id': cls.mrs.id})
        cls.cc_nce = CostCenter.create({'name': 'Nice', 'code': 'NCE-01', 'agency_id': cls.nce.id})
        cls.cc_lyo = CostCenter.create({'name': 'Lyon', 'code': 'LYO-01', 'agency_id': cls.lyo.id})

        cls.user_tech_mrs = new_test_user(
            cls.env, login='tech_mrs', name='Technicien Marseille', groups='telecom_core.group_telecom_user',
            telecom_agency_ids=[(6, 0, cls.mrs.ids)], telecom_agency_id=cls.mrs.id)
        cls.user_dir_sud = new_test_user(
            cls.env, login='dir_sud', name='Directeur Sud', groups='telecom_core.group_telecom_operations_director',
            telecom_agency_ids=[(6, 0, cls.dir_sud.ids)], telecom_agency_id=cls.nce.id)
        cls.user_management = new_test_user(
            cls.env, login='dg', name='Direction générale', groups='telecom_core.group_telecom_management')
        cls.user_no_agency = new_test_user(
            cls.env, login='sans_agence', name='Sans agence', groups='telecom_core.group_telecom_user')
        cls.user_admin = new_test_user(
            cls.env, login='admin_fonc', name='Administrateur fonctionnel', groups='telecom_core.group_telecom_admin')
