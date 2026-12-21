from datetime import datetime, timedelta, timezone

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from ..storage.base import DEFAULT_PREFIX, clean_prefix


class IsdMediaCleanupRule(models.Model):
    """Files of a folder that can go after some days, like the photos that
    other modules keep in the storage of ISD Media."""

    _name = 'isd.media.cleanup.rule'
    _description = 'Media Cleanup Rule'
    _order = 'prefix'

    prefix = fields.Char(
        required=True,
        help="Folder of the files, as the module that keeps them gives it, e.g. isd_photobooth.")
    days = fields.Integer(
        'Keep (days)', required=True, default=3,
        help="Files older than this are deleted when the rule runs.")
    active = fields.Boolean(default=True)
    last_run = fields.Datetime(readonly=True)
    last_deleted = fields.Integer('Deleted last time', readonly=True)

    _prefix_unique = models.Constraint(
        'unique(prefix)',
        'There is already a rule for this folder.',
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('prefix'):
                vals['prefix'] = self._checked_prefix(vals['prefix'])
        return super().create(vals_list)

    def write(self, vals):
        if vals.get('prefix'):
            vals['prefix'] = self._checked_prefix(vals['prefix'])
        return super().write(vals)

    @api.model
    def _checked_prefix(self, prefix):
        try:
            prefix = clean_prefix(prefix)
        except ValueError:
            raise ValidationError(_(
                "The folder may only have lower case letters, digits, '-', '_' and '/'."))
        if prefix.split('/')[0] == DEFAULT_PREFIX:
            raise ValidationError(_(
                "The folder %s holds the files of the media library: it cannot be cleaned.",
                DEFAULT_PREFIX))
        return prefix

    @api.constrains('days')
    def _check_days(self):
        if any(rule.days < 1 for rule in self):
            raise ValidationError(_("Keep the files at least 1 day."))

    def _providers(self):
        """Local storage always, S3 too when it is set up."""
        from ..storage.local_storage import LocalStorageProvider
        from ..storage.s3_storage import S3StorageProvider
        providers = [LocalStorageProvider(self.env)]
        s3 = S3StorageProvider(self.env)
        if s3.is_configured():
            providers.append(s3)
        return providers

    def _run(self):
        """Delete the old files of these rules; return how many went."""
        providers = self._providers()
        total = 0
        for rule in self:
            before = datetime.now(timezone.utc) - timedelta(days=rule.days)
            deleted = sum(provider.delete_older_than(rule.prefix, before) for provider in providers)
            rule.write({'last_run': fields.Datetime.now(), 'last_deleted': deleted})
            total += deleted
        return total

    def action_clean_now(self):
        """The button: the selected rules, or all active ones from Settings."""
        rules = (self or self.with_context(active_test=True).search([])).filtered('active')
        if not rules:
            raise UserError(_("Add a cleanup rule first."))
        total = rules._run()
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _("Old media deleted"),
                'message': _("%(count)s file(s) deleted for %(folders)s.",
                             count=total, folders=', '.join(rules.mapped('prefix'))),
                'type': 'success' if total else 'info',
            },
        }

    @api.model
    def _ensure_rule(self, prefix, days):
        """For a module that keeps files: a rule for its folder, once.

        A rule already there, even archived, is left as the admin set it.
        """
        prefix = self._checked_prefix(prefix)
        rule = self.sudo().with_context(active_test=False).search([('prefix', '=', prefix)], limit=1)
        return rule or self.sudo().create({'prefix': prefix, 'days': days})
