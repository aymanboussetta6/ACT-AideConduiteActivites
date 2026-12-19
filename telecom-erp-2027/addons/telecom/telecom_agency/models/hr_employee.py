from odoo import api, fields, models
from odoo.exceptions import ValidationError

STAFF_CATEGORIES = [
    ('employee', 'Salarié'),
    ('temporary', 'Intérimaire'),
    ('subcontractor', 'Sous-traitant'),
]


class HrEmployee(models.Model):
    """Affectation des collaborateurs : agence, centre de coûts, catégorie de personnel.

    La catégorie de personnel est opérationnelle (règles de pointage et de coût) et distincte du type de
    contrat RH natif d'Odoo (``employee_type_id``, réservé aux responsables RH).
    """
    _name = 'hr.employee'
    _inherit = ['hr.employee', 'telecom.agency.mixin']

    telecom_staff_category = fields.Selection(
        STAFF_CATEGORIES, string='Catégorie de personnel', default='employee', required=True,
        help='Salarié, intérimaire ou sous-traitant : détermine les règles de pointage et de coût.',
    )
    telecom_supplier_id = fields.Many2one(
        'res.partner', string="Entreprise d'origine",
        help="Agence d'intérim ou entreprise sous-traitante dont dépend ce collaborateur.",
    )

    @api.constrains('telecom_staff_category', 'telecom_supplier_id')
    def _check_telecom_supplier(self):
        for employee in self:
            if employee.telecom_staff_category in ('temporary', 'subcontractor') and not employee.telecom_supplier_id:
                raise ValidationError(self.env._(
                    "%(employee)s : indiquer l'agence d'intérim ou l'entreprise sous-traitante.",
                    employee=employee.name))
