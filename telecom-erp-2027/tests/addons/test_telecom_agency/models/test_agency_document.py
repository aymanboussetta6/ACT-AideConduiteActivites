from odoo import fields, models


class TestTelecomAgencyDocument(models.Model):
    """Document factice rattaché à une agence, protégé comme le seront les affaires."""
    _name = 'test.telecom.agency.document'
    _inherit = ['telecom.agency.mixin']
    _description = 'Document de test par agence'

    name = fields.Char(required=True)
    agency_id = fields.Many2one(required=True)
