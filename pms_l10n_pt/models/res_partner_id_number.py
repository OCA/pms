# Copyright 2026 Commit [Sun]
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
from odoo import models

from ..tools.citizen_card import is_valid_citizen_card


class ResPartnerIdNumber(models.Model):
    _inherit = "res.partner.id_number"

    def _pt_citizen_card_is_valid(self):
        """Used by the validation code of the citizen card category."""
        self.ensure_one()
        return is_valid_citizen_card(self.name)
