# Copyright 2026 Commit [Sun]
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
import re

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from ..tools import siba

SIBA_CONFIG_FIELDS = {
    "siba_enabled",
    "siba_environment",
    "siba_start_date",
    "siba_vat",
    "siba_establishment",
    "siba_access_key",
    "siba_abbreviation",
    "siba_contact_name",
    "name",
    "street",
    "city",
    "zip",
    "phone",
}


class PmsProperty(models.Model):
    _inherit = "pms.property"

    rnet = fields.Char(
        string="RNET number",
        help="Registration number of the establishment in the Portuguese "
        "national register of tourist establishments (RNET)",
    )
    siba_enabled = fields.Boolean(
        string="Send bulletins to SIBA",
        help="Send to SIBA the accommodation bulletins of the foreign guests "
        "of this property (Portugal)",
    )
    siba_environment = fields.Selection(
        string="SIBA environment",
        help="Test sends to the SIBA test service with its public credentials: "
        "use it only with fictitious guests",
        selection=[("test", "Test"), ("production", "Production")],
        default="test",
        required=True,
    )
    siba_start_date = fields.Date(
        string="Communicate guests from",
        help="Only entries and exits from this date are sent to SIBA. Guests "
        "already reported by a previous system are left out",
    )
    siba_vat = fields.Char(
        string="SIBA NIF",
        help="Tax number (NIF) of the operator of the establishment, as "
        "registered in SIBA",
    )
    siba_establishment = fields.Char(
        string="SIBA establishment",
        help="Number of the establishment in SIBA",
        default="00",
    )
    siba_access_key = fields.Char(
        string="SIBA access key",
        help="Access key of the establishment for the SIBA web service",
        groups="pms.group_pms_manager",
        copy=False,
    )
    siba_abbreviation = fields.Char(
        string="Short name in SIBA",
        help="Abbreviation of the establishment sent to SIBA (15 characters)",
        compute="_compute_siba_abbreviation",
        store=True,
        readonly=False,
    )
    siba_contact_name = fields.Char(
        string="SIBA contact",
        help="Contact person of the establishment sent to SIBA",
    )
    siba_file_number = fields.Integer(
        string="Last SIBA file number",
        readonly=True,
        copy=False,
    )
    siba_missing_configuration = fields.Text(
        string="Missing SIBA configuration",
        compute="_compute_siba_missing_configuration",
    )

    @api.depends("name")
    def _compute_siba_abbreviation(self):
        for record in self:
            if not record.siba_abbreviation and record.name:
                record.siba_abbreviation = siba.free_text(record.name, 15)

    @api.depends(lambda self: list(SIBA_CONFIG_FIELDS))
    def _compute_siba_missing_configuration(self):
        for record in self:
            record.siba_missing_configuration = "\n".join(
                record._siba_missing_configuration()
            )

    @api.constrains("siba_vat", "siba_establishment")
    def _check_siba_credentials(self):
        for record in self:
            if record.siba_vat and not re.fullmatch(r"\d{9}", record._siba_clean_vat()):
                raise ValidationError(_("The SIBA NIF must have 9 digits."))
            if record.siba_establishment and not re.fullmatch(
                r"\d{1,2}", record.siba_establishment
            ):
                raise ValidationError(
                    _("The SIBA establishment must be a number of up to 2 digits.")
                )

    def write(self, vals):
        res = super().write(vals)
        if SIBA_CONFIG_FIELDS & set(vals):
            # Bulletins held back by the configuration go out as soon as it
            # is complete.
            self.env["pms.siba.communication"].sudo().search(
                [("pms_property_id", "in", self.ids), ("state", "=", "blocked")]
            )._siba_enqueue()
        return res

    def _siba_clean_vat(self):
        return re.sub(r"\D", "", self.siba_vat or "")

    def _siba_missing_configuration(self):
        """Labels of what the property lacks to send bulletins to SIBA."""
        self.ensure_one()
        missing = []
        if not self.siba_enabled:
            missing.append(_("SIBA is not enabled"))
        if self.siba_environment == "production":
            prop = self.sudo()
            if not prop.siba_vat:
                missing.append(_("SIBA NIF"))
            if not prop.siba_establishment:
                missing.append(_("SIBA establishment"))
            if not prop.siba_access_key:
                missing.append(_("SIBA access key"))
        zip_code, zip_zone = siba.postal_code(self.zip)
        checks = [
            (self.name, _("Name")),
            (self.siba_abbreviation, _("Short name in SIBA")),
            (self.street, _("Street")),
            (self.city, _("City")),
            (len(zip_code) == 4 and len(zip_zone) == 3, _("Postal code (NNNN-NNN)")),
            (siba.phone_number(self.phone), _("Phone")),
            (self.siba_contact_name, _("SIBA contact")),
        ]
        missing += [label for value, label in checks if not value]
        return missing

    def _siba_credentials(self):
        """Unit (NIF), establishment and access key used for the environment."""
        self.ensure_one()
        if self.siba_environment != "production":
            return siba.TEST_CREDENTIALS
        prop = self.sudo()
        return (
            prop._siba_clean_vat(),
            (prop.siba_establishment or "").zfill(2),
            prop.siba_access_key,
        )

    def _siba_url(self):
        self.ensure_one()
        return siba.URLS[self.siba_environment]

    def _siba_header(self):
        """Establishment block of the file: SIBA updates its record with it."""
        self.ensure_one()
        unit, establishment, _key = self._siba_credentials()
        zip_code, zip_zone = siba.postal_code(self.zip)
        phone = siba.phone_number(self.phone)
        return {
            "Codigo_Unidade_Hoteleira": unit,
            "Estabelecimento": establishment,
            "Nome": siba.free_text(self.name, 40),
            "Abreviatura": siba.free_text(self.siba_abbreviation, 15),
            "Morada": siba.free_text(self.street, 40),
            "Localidade": siba.free_text(self.city, 30),
            "Codigo_Postal": zip_code,
            "Zona_Postal": zip_zone,
            "Telefone": phone,
            "Fax": phone,
            "Nome_Contacto": siba.free_text(self.siba_contact_name, 40),
            "Email_Contacto": (self.email or "")[:140],
        }

    def _siba_next_file_number(self):
        """Next Numero_Ficheiro of the property, locking it until commit."""
        self.ensure_one()
        self.flush_recordset(["siba_file_number"])
        self.env.cr.execute(
            "SELECT siba_file_number FROM pms_property WHERE id = %s FOR UPDATE",
            (self.id,),
        )
        current = self.env.cr.fetchone()[0] or 0
        number = current + 1 if current < siba.MAX_FILE_NUMBER else 1
        self.env.cr.execute(
            "UPDATE pms_property SET siba_file_number = %s WHERE id = %s",
            (number, self.id),
        )
        self.invalidate_recordset(["siba_file_number"], flush=False)
        return number
