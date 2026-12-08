# Copyright 2026 Commit [Sun]
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
from odoo import fields, models


class ResPartnerIdCategory(models.Model):
    _inherit = "res.partner.id_category"

    siba_document_type = fields.Selection(
        string="SIBA document type",
        help="Document type sent to SIBA (Portugal) in the guest bulletin",
        selection=[
            ("B", "Identity card"),
            ("P", "Passport"),
            ("O", "Other document"),
        ],
        default="O",
    )
