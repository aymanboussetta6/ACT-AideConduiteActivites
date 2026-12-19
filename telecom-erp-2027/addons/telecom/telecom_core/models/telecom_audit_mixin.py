from odoo import api, models


class TelecomAuditMixin(models.AbstractModel):
    """Historisation des opérations dans ``telecom.audit.log``.

    Usage dans un modèle métier ::

        class TelecomProduction(models.Model):
            _name = 'telecom.production'
            _inherit = ['telecom.audit.mixin']
            _telecom_audit_fields = ('quantity', 'price_unit', 'technician_id')

    * création et suppression : toujours journalisées ;
    * modification : journalisée champ par champ, pour les champs de ``_telecom_audit_fields``
      (ancienne et nouvelle valeur lisibles).
    """
    _name = 'telecom.audit.mixin'
    _description = "Mixin d'historisation ERP Télécom"

    # Champs dont la modification est historisée (à définir dans chaque modèle).
    _telecom_audit_fields = ()

    @api.model
    def _telecom_format_value(self, record, fname):
        field = record._fields[fname]
        value = record[fname]
        if field.type == 'boolean':
            return 'Oui' if value else 'Non'
        exported = field.convert_to_export(value, record)
        return '' if exported is None or exported is False else str(exported)

    def _telecom_audit_snapshot(self, fnames):
        return {
            record.id: {fname: self._telecom_format_value(record, fname) for fname in fnames}
            for record in self
        }

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        self.env['telecom.audit.log']._log(records, 'create')
        return records

    def write(self, vals):
        fnames = [f for f in self._telecom_audit_fields if f in vals]
        if not fnames:
            return super().write(vals)
        before = self._telecom_audit_snapshot(fnames)
        result = super().write(vals)
        after = self._telecom_audit_snapshot(fnames)
        changes = {}
        for record_id, old_values in before.items():
            diff = [
                (fname, old_values[fname], after[record_id][fname])
                for fname in fnames
                if old_values[fname] != after[record_id][fname]
            ]
            if diff:
                changes[record_id] = diff
        if changes:
            self.env['telecom.audit.log']._log(self.browse(list(changes)), 'write', changes=changes)
        return result

    def unlink(self):
        self.env['telecom.audit.log']._log(self, 'unlink')
        return super().unlink()
