from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Instances installées avant la 20.0.1.1.0 : création des connecteurs de reprise."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['telecom.connector']._telecom_create_reprise_connectors()
