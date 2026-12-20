from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    telecom_is_operator = fields.Boolean(
        string='Opérateur télécom',
        help="Opérateur pour lequel les travaux sont réalisés (donneur d'ordre final), "
             "client direct ou non.")
    telecom_operator_code = fields.Char(string='Code opérateur', help='Code court, ex. ORA, FRE.')

    _telecom_operator_code_unique = models.Constraint(
        'UNIQUE(telecom_operator_code)', 'Ce code opérateur existe déjà.')

    @staticmethod
    def _telecom_normalize(vals):
        if vals.get('telecom_operator_code'):
            vals['telecom_operator_code'] = vals['telecom_operator_code'].strip().upper()
        return vals

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([self._telecom_normalize(vals) for vals in vals_list])

    def write(self, vals):
        return super().write(self._telecom_normalize(vals))
