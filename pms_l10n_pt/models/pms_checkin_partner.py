# Copyright 2026 Commit [Sun]
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
import json

import pytz

from odoo import _, fields, models
from odoo.exceptions import UserError

from ..tools import siba

# What SIBA needs from a foreign guest; a Portuguese guest is not reported.
FOREIGN_MANDATORY_FIELDS = [
    "firstname",
    "lastname",
    "nationality_id",
    "birthdate_date",
    "document_number",
    "document_type",
    "document_country_id",
    "country_id",
    "city",
]
PORTUGUESE_MANDATORY_FIELDS = ["firstname", "country_id"]
# Guest fields that go into the bulletin.
SIBA_GUEST_FIELDS = set(FOREIGN_MANDATORY_FIELDS) | {"lastname2"}


class PmsCheckinPartner(models.Model):
    _inherit = "pms.checkin.partner"

    siba_communication_ids = fields.One2many(
        string="SIBA bulletins",
        comodel_name="pms.siba.communication",
        inverse_name="checkin_partner_id",
        readonly=True,
    )

    def _checkin_mandatory_fields(self):
        mandatory_fields = super()._checkin_mandatory_fields()
        if self._siba_is_portuguese_property():
            extra_fields = (
                FOREIGN_MANDATORY_FIELDS
                if self._siba_is_foreigner()
                else PORTUGUESE_MANDATORY_FIELDS
            )
            mandatory_fields = mandatory_fields + [
                field for field in extra_fields if field not in mandatory_fields
            ]
        return mandatory_fields

    def write(self, vals):
        previous_states = (
            {record.id: record.state for record in self} if "state" in vals else {}
        )
        res = super().write(vals)
        if "state" in vals:
            for record in self:
                previous, current = previous_states[record.id], record.state
                if previous == current:
                    continue
                if current == "onboard":
                    record._siba_on_entry()
                elif current == "done":
                    record._siba_on_exit()
                elif previous == "onboard":
                    record._siba_on_entry_undone()
        if SIBA_GUEST_FIELDS & set(vals):
            self._siba_check_sent_data()
        return res

    # Rules

    def _siba_property(self):
        return self.reservation_id.pms_property_id or self.pms_property_id

    def _siba_is_portuguese_property(self):
        return self._siba_property().country_id.code == "PT"

    def _siba_is_foreigner(self):
        # With no nationality yet the guest is handled as a foreigner, who
        # needs the full bulletin. A dual national with the Portuguese
        # nationality is Portuguese and is not reported.
        return self.nationality_id.code != "PT"

    def _siba_applies(self, day):
        """Whether a movement of this guest on that day goes to SIBA."""
        self.ensure_one()
        pms_property = self._siba_property()
        return bool(
            pms_property.siba_enabled
            and pms_property.country_id.code == "PT"
            and self.reservation_id.overnight_room
            and self._siba_is_foreigner()
            and day
            and (
                not pms_property.siba_start_date or day >= pms_property.siba_start_date
            )
        )

    def _siba_exit_date(self):
        """Local departure date, never after the booked checkout.

        The automatic checkout runs a day late: its departure time must not
        move the exit reported to SIBA. The state is written before the
        departure, so a guest leaving right now may not have it yet."""
        self.ensure_one()
        checkout = self.reservation_id.checkout
        departure = self.departure or fields.Datetime.now()
        timezone = pytz.timezone(self._siba_property().tz or "UTC")
        local_day = pytz.utc.localize(departure).astimezone(timezone).date()
        return min(local_day, checkout) if checkout else local_day

    # Events

    def _siba_active_communications(self, event):
        return self.siba_communication_ids.filtered(
            lambda c: c.event == event and c.state != "cancelled"
        )

    def _siba_on_entry(self):
        self.ensure_one()
        entry_date = self.reservation_id.checkin
        if not self._siba_applies(entry_date) or self._siba_active_communications(
            "entry"
        ):
            return
        self.env["pms.siba.communication"].sudo().create(
            self._siba_communication_vals("entry", entry_date)
        )._siba_enqueue()

    def _siba_on_exit(self):
        self.ensure_one()
        exit_date = self._siba_exit_date()
        if not self._siba_applies(exit_date) or self._siba_active_communications(
            "exit"
        ):
            return
        entry = self._siba_active_communications("entry")[:1]
        if entry and entry.state != "sent":
            # The entry has not gone out yet: one bulletin with both dates.
            entry.sudo().exit_date = exit_date
            return
        vals = self._siba_communication_vals(
            "exit", self.reservation_id.checkin, exit_date
        )
        vals["entry_communication_id"] = entry.id
        self.env["pms.siba.communication"].sudo().create(vals)._siba_enqueue()

    def _siba_on_entry_undone(self):
        self.ensure_one()
        for communication in self._siba_active_communications("entry").sudo():
            if communication.state == "sent":
                communication.write(
                    {
                        "correction_needed": True,
                        "correction_reason": _(
                            "The check-in was undone after the bulletin was sent."
                        ),
                    }
                )
            else:
                communication.state = "cancelled"

    def _siba_check_sent_data(self):
        """Flag the bulletins already sent whose guest data has changed."""
        for record in self:
            sent = record.siba_communication_ids.filtered(
                lambda c: c.state == "sent" and not c.correction_needed
            )
            if not sent:
                continue
            try:
                current = record._siba_guest_values()
            except UserError:
                current = None
            for communication in sent.sudo():
                if current != json.loads(communication.bulletin_data or "{}").get(
                    "guest"
                ):
                    communication.write(
                        {
                            "correction_needed": True,
                            "correction_reason": _(
                                "The guest data changed after the bulletin was sent."
                            ),
                        }
                    )

    def _siba_communication_vals(self, event, entry_date, exit_date=False):
        self.ensure_one()
        return {
            "checkin_partner_id": self.id,
            "reservation_id": self.reservation_id.id,
            "pms_property_id": self._siba_property().id,
            "guest_name": self.name,
            "event": event,
            "entry_date": entry_date,
            "exit_date": exit_date,
        }

    # Bulletin

    def _siba_guest_values(self):
        """Guest part of the bulletin, in SIBA format.

        Raises UserError with every missing or invalid datum."""
        self.ensure_one()
        lastname = " ".join(
            part for part in (self.lastname, getattr(self, "lastname2", False)) if part
        )
        values = {
            "Apelido": siba.name_text(lastname, 40),
            "Nome": siba.name_text(self.firstname, 40),
            "Nacionalidade": siba.country_code(self.nationality_id),
            "Data_Nascimento": siba.date_value(self.birthdate_date),
            "Documento_Identificacao": siba.document_number(self.document_number),
            "Pais_Emissor_Documento": siba.country_code(self.document_country_id),
            "Tipo_Documento": self.document_type.siba_document_type,
            "Pais_Residencia_Origem": siba.country_code(self.country_id),
            "Local_Residencia_Origem": siba.free_text(self.city, 30),
        }
        countries = {
            "Nacionalidade": self.nationality_id,
            "Pais_Emissor_Documento": self.document_country_id,
            "Pais_Residencia_Origem": self.country_id,
        }
        labels = {
            "Apelido": _("Last name"),
            "Nacionalidade": _("Nationality"),
            "Data_Nascimento": _("Birth date"),
            "Documento_Identificacao": _("Document number"),
            "Pais_Emissor_Documento": _("Document country"),
            "Tipo_Documento": _("Document type"),
            "Pais_Residencia_Origem": _("Country of residence"),
            "Local_Residencia_Origem": _("City of residence"),
        }
        problems = []
        for key, label in labels.items():
            if values[key]:
                continue
            country = countries.get(key)
            if country:
                problems.append(
                    _("%(field)s (%(country)s has no SIBA code)")
                    % {"field": label, "country": country.name}
                )
            else:
                problems.append(label)
        if problems:
            raise UserError(
                _("SIBA data missing or not valid for %(guest)s: %(problems)s")
                % {"guest": self.name, "problems": ", ".join(problems)}
            )
        return values
