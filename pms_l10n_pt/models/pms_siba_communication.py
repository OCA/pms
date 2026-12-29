# Copyright 2026 Commit [Sun]
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
import json
import logging
from datetime import timedelta
from urllib.parse import quote

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from odoo.addons.queue_job.job import identity_exact

from ..tools import siba

_logger = logging.getLogger(__name__)

# Minutes to wait before each new attempt when SIBA cannot be reached.
RETRY_DELAYS = (1, 5, 15, 60, 180, 360, 720)
SIBA_EMAIL = "siba@ssi.gov.pt"
# Working days the law gives to report an entry or an exit.
LEGAL_WORKING_DAYS = 3


class PmsSibaCommunication(models.Model):
    _name = "pms.siba.communication"
    _description = "SIBA bulletin"
    _order = "id desc"
    _rec_name = "guest_name"

    checkin_partner_id = fields.Many2one(
        string="Guest",
        comodel_name="pms.checkin.partner",
        ondelete="set null",
        index=True,
        readonly=True,
    )
    reservation_id = fields.Many2one(
        string="Reservation",
        comodel_name="pms.reservation",
        ondelete="set null",
        index=True,
        readonly=True,
    )
    pms_property_id = fields.Many2one(
        string="Property",
        comodel_name="pms.property",
        required=True,
        index=True,
        readonly=True,
    )
    company_id = fields.Many2one(
        related="pms_property_id.company_id",
        store=True,
    )
    guest_name = fields.Char(string="Guest name", readonly=True)
    event = fields.Selection(
        selection=[("entry", "Entry"), ("exit", "Exit")],
        required=True,
        readonly=True,
    )
    entry_date = fields.Date(required=True, readonly=True)
    exit_date = fields.Date(readonly=True)
    entry_communication_id = fields.Many2one(
        string="Entry bulletin",
        help="Bulletin of the entry, whose data the exit repeats",
        comodel_name="pms.siba.communication",
        ondelete="set null",
        readonly=True,
    )
    state = fields.Selection(
        selection=[
            ("pending", "Pending"),
            ("blocked", "Missing configuration"),
            ("sent", "Sent"),
            ("error", "Rejected"),
            ("cancelled", "Cancelled"),
        ],
        default="pending",
        required=True,
        readonly=True,
        index=True,
    )
    deadline = fields.Date(
        help="Last day to report the movement to SIBA (3 working days)",
        compute="_compute_deadline",
        store=True,
    )
    message = fields.Text(
        help="Result of the last attempt",
        readonly=True,
    )
    error_codes = fields.Char(
        string="SIBA codes",
        help="Return codes of SIBA in the last attempt",
        readonly=True,
    )
    attempt_count = fields.Integer(
        string="Attempts",
        readonly=True,
    )
    file_number = fields.Integer(
        string="File number",
        help="Numero_Ficheiro of the last file sent",
        readonly=True,
    )
    sent_date = fields.Datetime(readonly=True)
    correction_needed = fields.Boolean(
        help="The data sent no longer matches the guest: SIBA has to be "
        "asked by email to correct it",
        readonly=True,
    )
    correction_reason = fields.Text(readonly=True)
    bulletin_data = fields.Text(
        help="Bulletin data sent to SIBA (JSON)",
        readonly=True,
        groups="pms.group_pms_manager",
    )
    request_xml = fields.Text(
        string="File sent",
        readonly=True,
        groups="pms.group_pms_manager",
    )
    response_text = fields.Text(
        string="SIBA response",
        readonly=True,
        groups="pms.group_pms_manager",
    )

    @api.depends("event", "entry_date", "exit_date")
    def _compute_deadline(self):
        for record in self:
            day = record.entry_date
            if record.event == "exit":
                day = record.exit_date or record.entry_date
            record.deadline = day and self._add_working_days(day, LEGAL_WORKING_DAYS)

    @staticmethod
    def _add_working_days(day, count):
        while count:
            day += timedelta(days=1)
            if day.weekday() < 5:
                count -= 1
        return day

    # Queue

    def _siba_enqueue(self, delay_minutes=0):
        for record in self.filtered(lambda r: r.state in ("pending", "blocked")):
            record.state = "pending"
            record.with_delay(
                description=_("SIBA bulletin of %s") % record.guest_name,
                eta=delay_minutes * 60 or None,
                identity_key=identity_exact,
            )._siba_send_job()

    def _siba_send_job(self):
        """Queue job: send this bulletin if it is still pending."""
        self.ensure_one()
        record = self.sudo()
        # Two jobs of the same bulletin never send it twice: the second one
        # waits here and finds it already sent.
        self.env.cr.execute(
            "SELECT id FROM pms_siba_communication WHERE id = %s FOR UPDATE",
            (record.id,),
        )
        record.invalidate_recordset()
        if record.state != "pending":
            return _("Nothing to send: the bulletin is %s.") % record.state
        return record._siba_send()

    def _siba_send(self):
        self.ensure_one()
        pms_property = self.pms_property_id
        missing = pms_property._siba_missing_configuration()
        if missing:
            return self._siba_set_result(
                "blocked",
                _("Missing configuration: %s") % ", ".join(missing),
            )
        start_date = pms_property.siba_start_date
        if start_date and (self.exit_date or self.entry_date) < start_date:
            return self._siba_set_result(
                "cancelled",
                _("Movement before %s: not reported.") % start_date,
            )
        try:
            bulletin = self._siba_bulletin()
        except UserError as error:
            return self._siba_set_result("error", str(error))
        file_number = pms_property._siba_next_file_number()
        xml_bytes = siba.build_xml(
            pms_property._siba_header(),
            [bulletin],
            file_number,
            fields.Date.context_today(self.with_context(tz=pms_property.tz)),
        )
        problems = siba.schema_errors(xml_bytes)
        if problems:
            return self._siba_set_result("error", "\n".join(problems))
        self.write(
            {
                "file_number": file_number,
                "request_xml": xml_bytes.decode(),
                "attempt_count": self.attempt_count + 1,
            }
        )
        unit, establishment, access_key = pms_property._siba_credentials()
        try:
            content = siba.post(
                pms_property._siba_url(),
                siba.soap_envelope(unit, establishment, access_key, xml_bytes),
            )
            errors = siba.parse_response(content)
        except siba.SibaTransportError as error:
            return self._siba_retry(str(error))
        self.response_text = content.decode(errors="replace")
        if not errors:
            self.write(
                {
                    "bulletin_data": json.dumps(
                        {"guest": self._siba_guest_part(bulletin)}
                    ),
                    "sent_date": fields.Datetime.now(),
                }
            )
            return self._siba_set_result("sent", _("Accepted by SIBA."))
        codes = {code for _line, code, _description in errors}
        message = "\n".join(
            f"[{code}] {description}" for _line, code, description in errors
        )
        self.error_codes = ", ".join(sorted(codes))
        if siba.CODE_TRY_LATER in codes:
            return self._siba_retry(message)
        if siba.CODE_AUTHENTICATION in codes:
            return self._siba_set_result("blocked", message)
        return self._siba_set_result("error", message)

    def _siba_retry(self, message):
        attempt = self.attempt_count
        if attempt > len(RETRY_DELAYS):
            return self._siba_set_result(
                "error",
                _("SIBA could not be reached after %(count)s attempts: %(error)s")
                % {"count": attempt, "error": message},
            )
        self._siba_set_result("pending", message)
        self._siba_enqueue(delay_minutes=RETRY_DELAYS[attempt - 1])
        return message

    def _siba_set_result(self, state, message):
        self.write({"state": state, "message": message})
        # The message may carry guest data: it stays out of the server log.
        _logger.info("SIBA bulletin %s: %s", self.id, state)
        return message

    # Bulletin

    def _siba_bulletin(self):
        """Bulletin values: an exit repeats what the entry sent."""
        self.ensure_one()
        guest = False
        if self.event == "exit" and self.entry_communication_id.bulletin_data:
            guest = json.loads(self.entry_communication_id.bulletin_data)["guest"]
        if not guest:
            if not self.checkin_partner_id:
                raise UserError(_("The guest of this bulletin no longer exists."))
            guest = self.checkin_partner_id._siba_guest_values()
        bulletin = dict(guest)
        bulletin["Data_Entrada"] = siba.date_value(self.entry_date)
        if self.exit_date:
            bulletin["Data_Saida"] = siba.date_value(self.exit_date)
        return bulletin

    @staticmethod
    def _siba_guest_part(bulletin):
        return {
            key: value
            for key, value in bulletin.items()
            if key not in ("Data_Entrada", "Data_Saida")
        }

    # Actions

    def action_retry(self):
        to_retry = self.filtered(lambda r: r.state in ("error", "blocked"))
        to_retry.sudo().write({"state": "pending", "attempt_count": 0})
        to_retry.sudo()._siba_enqueue()

    def action_cancel(self):
        if self.filtered(lambda r: r.state == "sent"):
            raise UserError(
                _("A bulletin already sent cannot be cancelled: ask SIBA by email.")
            )
        self.sudo().write({"state": "cancelled"})

    def action_correction_email(self):
        """Open the mail client with the correction request for SIBA."""
        self.ensure_one()
        # SIBA is Portuguese: write to it in Portuguese when it is installed.
        lang = "pt_PT" if self.env["res.lang"]._lang_get("pt_PT") else self.env.lang
        return self.with_context(lang=lang)._siba_correction_mailto()

    def _siba_correction_mailto(self):
        header = self.pms_property_id._siba_header()
        subject = _(
            "Correction of bulletin: %(guest)s (%(unit)s/%(establishment)s)"
        ) % {
            "guest": self.guest_name,
            "unit": header["Codigo_Unidade_Hoteleira"],
            "establishment": header["Estabelecimento"],
        }
        body = _(
            "Dear SIBA team,\n\n"
            "Please correct the bulletin of %(guest)s, entry on %(entry)s, "
            "sent on %(sent)s (file %(file)s).\n\n"
            "Reason: %(reason)s\n\n"
            "Correct data: \n\n"
            "Best regards,\n%(property)s"
        ) % {
            "guest": self.guest_name,
            "entry": self.entry_date,
            "sent": self.sent_date and self.sent_date.date(),
            "file": self.file_number,
            "reason": self.correction_reason or "",
            "property": self.pms_property_id.name,
        }
        return {
            "type": "ir.actions.act_url",
            "url": f"mailto:{SIBA_EMAIL}?subject={quote(subject)}&body={quote(body)}",
            "target": "new",
        }

    def action_correction_done(self):
        self.sudo().write({"correction_needed": False})
