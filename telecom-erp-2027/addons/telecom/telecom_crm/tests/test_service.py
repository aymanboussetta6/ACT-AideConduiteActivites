from psycopg2 import IntegrityError

from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import TelecomCrmCase


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomService(TelecomCrmCase):

    def test_product_created_and_synchronised(self):
        service = self.svc_connection
        product = service.product_id
        self.assertEqual(service.code, 'RACC-FTTH')
        self.assertEqual(service.display_name, '[RACC-FTTH] Raccordement FTTH')
        self.assertEqual((product.type, product.default_code, product.name),
                         ('service', 'RACC-FTTH', 'Raccordement FTTH'))
        self.assertTrue(product.sale_ok)
        self.assertFalse(product.purchase_ok)
        self.assertEqual(product.invoice_policy, 'delivery')
        self.assertEqual(self.svc_cable.product_id.uom_id, self.meter)
        self.assertEqual(product.telecom_service_ids, service)

        service.write({'name': 'Raccordement client FTTH', 'code': 'racc-01'})
        self.assertEqual((product.name, product.default_code), ('Raccordement client FTTH', 'RACC-01'))
        service.active = False
        self.assertFalse(product.active)

    def test_code_unique(self):
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError), self.cr.savepoint():
            self.env['telecom.service'].create({'code': 'Racc-FTTH', 'name': 'Doublon'})

    def test_operator_code(self):
        self.assertEqual(self.operator.telecom_operator_code, 'ALP')

    def test_access(self):
        Service = self.env['telecom.service']
        self.assertTrue(Service.with_user(self.user_tech).search([('id', '=', self.svc_study.id)]))
        with self.assertRaises(AccessError):
            Service.with_user(self.user_tech).create({'code': 'X', 'name': 'Interdit'})
        # Les prix ne sont pas visibles des techniciens.
        with self.assertRaises(AccessError):
            self.bpu.with_user(self.user_tech).read(['name'])
        self.assertTrue(self.bpu.with_user(self.user_pm).line_ids)
        with self.assertRaises(AccessError):
            self.bpu.with_user(self.user_pm).copy()
        service = Service.with_user(self.user_director).create({'code': 'NEW', 'name': 'Nouvelle prestation'})
        self.assertTrue(service.product_id)
