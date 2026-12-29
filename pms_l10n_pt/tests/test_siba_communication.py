# Copyright 2026 Commit [Sun]
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
import json
from datetime import date, timedelta
from unittest.mock import patch

from odoo.exceptions import UserError

from odoo.addons.queue_job.tests.common import trap_jobs

from ..models.pms_siba_communication import RETRY_DELAYS
from ..tools import siba
from .common import POST, TestPmsL10nPt, siba_error, siba_ok


class TestSibaCommunication(TestPmsL10nPt):
    def _communications(self, checkin):
        return self.env["pms.siba.communication"].search(
            [("checkin_partner_id", "=", checkin.id)], order="id"
        )

    def _onboard(self, checkin, response=None):
        with trap_jobs() as trap:
            checkin.action_on_board()
            if response is not None:
                with patch(POST, return_value=response):
                    trap.perform_enqueued_jobs()
        return self._communications(checkin)

    def _leave(self, checkin, response=None):
        with trap_jobs() as trap:
            checkin.action_done()
            if response is not None:
                with patch(POST, return_value=response):
                    trap.perform_enqueued_jobs()
        return self._communications(checkin)

    # Entry

    def test_entry_of_a_foreign_guest_is_queued(self):
        checkin = self._guest()
        with trap_jobs() as trap:
            checkin.action_on_board()
            entry = self._communications(checkin)
            trap.assert_jobs_count(1)
            trap.assert_enqueued_job(entry._siba_send_job)
        self.assertEqual(entry.event, "entry")
        self.assertEqual(entry.state, "pending")
        self.assertEqual(entry.entry_date, self.today)
        self.assertEqual(entry.guest_name, checkin.name)

    def test_entry_sent(self):
        checkin = self._guest()
        with trap_jobs() as trap:
            checkin.action_on_board()
            with patch(POST, return_value=siba_ok()) as post:
                trap.perform_enqueued_jobs()
        entry = self._communications(checkin)
        self.assertEqual(entry.state, "sent")
        self.assertEqual(entry.file_number, 1)
        self.assertEqual(self.pms_property1.siba_file_number, 1)
        url, envelope = post.call_args.args
        self.assertEqual(url, siba.URLS["test"])
        self.assertIn(b"<UnidadeHoteleira>121212121</UnidadeHoteleira>", envelope)
        self.assertIn(b"<Apelido>MULLER</Apelido>", entry.request_xml.encode())
        self.assertIn(b"<Nacionalidade>D</Nacionalidade>", entry.request_xml.encode())
        self.assertNotIn(b"Data_Saida", entry.request_xml.encode())
        guest = json.loads(entry.bulletin_data)["guest"]
        self.assertEqual(guest["Documento_Identificacao"], "T22000129")

    def test_portuguese_guest_is_not_reported(self):
        checkin = self._guest(**self._portuguese_guest_vals())
        self.assertFalse(self._onboard(checkin))

    def test_nothing_is_reported_when_siba_is_off(self):
        self.pms_property1.siba_enabled = False
        self.assertFalse(self._onboard(self._guest()))

    def test_day_use_is_not_reported(self):
        day_use_class = self.env["pms.room.type.class"].create(
            {"name": "Meeting rooms", "default_code": "MTG", "overnight": False}
        )
        day_use = self.env["pms.room.type"].create(
            {
                "pms_property_ids": [self.pms_property1.id],
                "name": "Meeting room",
                "default_code": "MTG",
                "class_id": day_use_class.id,
            }
        )
        self.env["pms.room"].create(
            {
                "pms_property_id": self.pms_property1.id,
                "name": "M1",
                "room_type_id": day_use.id,
                "capacity": 2,
            }
        )
        reservation = self._create_reservation(room_type=day_use, nights=1)
        checkin = self._guest(reservation, **self._foreign_guest_vals())
        self.assertFalse(self._onboard(checkin))

    def test_entry_before_the_start_date_is_not_reported(self):
        self.pms_property1.siba_start_date = self.today + timedelta(days=1)
        checkin = self._guest()
        self.assertFalse(self._onboard(checkin))
        # The exit after the start date goes, with both dates.
        with patch(
            "odoo.addons.pms_l10n_pt.models.pms_checkin_partner."
            "PmsCheckinPartner._siba_exit_date",
            return_value=self.today + timedelta(days=2),
        ):
            communications = self._leave(checkin, siba_ok())
        self.assertEqual(communications.event, "exit")
        self.assertEqual(communications.state, "sent")
        self.assertFalse(communications.entry_communication_id)
        xml = communications.request_xml
        self.assertIn(f"<Data_Entrada>{self.today}T00:00:00</Data_Entrada>", xml)
        self.assertIn("<Data_Saida>", xml)

    # Exit

    def test_exit_repeats_the_entry_data(self):
        checkin = self._guest()
        entry = self._onboard(checkin, siba_ok())
        checkin.lastname = "Schmidt"
        self.assertTrue(entry.correction_needed)
        communications = self._leave(checkin, siba_ok())
        exit_bulletin = communications - entry
        self.assertEqual(exit_bulletin.event, "exit")
        self.assertEqual(exit_bulletin.entry_communication_id, entry)
        self.assertEqual(exit_bulletin.state, "sent")
        self.assertEqual(exit_bulletin.file_number, 2)
        self.assertIn("<Apelido>MULLER</Apelido>", exit_bulletin.request_xml)
        self.assertIn(
            f"<Data_Saida>{self.today}T00:00:00</Data_Saida>",
            exit_bulletin.request_xml,
        )

    def test_exit_before_the_entry_is_sent_goes_in_one_bulletin(self):
        checkin = self._guest()
        entry = self._onboard(checkin)
        self.assertEqual(entry.state, "pending")
        with trap_jobs() as trap:
            checkin.action_done()
            self.assertEqual(self._communications(checkin), entry)
            self.assertEqual(entry.exit_date, self.today)
            trap.assert_jobs_count(0)
        with patch(POST, return_value=siba_ok()):
            entry._siba_send_job()
        self.assertEqual(entry.state, "sent")
        self.assertIn("<Data_Saida>", entry.request_xml)

    def test_exit_date_is_never_after_the_checkout(self):
        checkin = self._guest()
        self._onboard(checkin, siba_ok())
        late = checkin.reservation_id.checkout + timedelta(days=1)
        checkin.departure = f"{late} 12:00:00"
        self.assertEqual(checkin._siba_exit_date(), checkin.reservation_id.checkout)

    # Undo and corrections

    def test_undo_before_sending_cancels(self):
        checkin = self._guest()
        entry = self._onboard(checkin)
        checkin.action_undo_onboard()
        self.assertEqual(entry.state, "cancelled")

    def test_undo_after_sending_asks_for_a_correction(self):
        checkin = self._guest()
        entry = self._onboard(checkin, siba_ok())
        checkin.action_undo_onboard()
        self.assertEqual(entry.state, "sent")
        self.assertTrue(entry.correction_needed)
        action = entry.action_correction_email()
        self.assertTrue(action["url"].startswith("mailto:siba@ssi.gov.pt?subject="))
        entry.action_correction_done()
        self.assertFalse(entry.correction_needed)

    def test_same_data_written_again_needs_no_correction(self):
        checkin = self._guest()
        entry = self._onboard(checkin, siba_ok())
        checkin.write(self._foreign_guest_vals())
        self.assertFalse(entry.correction_needed)

    def test_sent_bulletin_cannot_be_cancelled(self):
        entry = self._onboard(self._guest(), siba_ok())
        with self.assertRaises(UserError):
            entry.action_cancel()

    # SIBA answers

    def test_rejected_by_siba_and_retried(self):
        checkin = self._guest()
        entry = self._onboard(
            checkin, siba_error("12", "Registo 2 - Nacionalidade inválida")
        )
        self.assertEqual(entry.state, "error")
        self.assertEqual(entry.error_codes, "12")
        self.assertIn("Nacionalidade", entry.message)
        with trap_jobs() as trap:
            entry.action_retry()
            self.assertEqual(entry.state, "pending")
            with patch(POST, return_value=siba_ok()):
                trap.perform_enqueued_jobs()
        self.assertEqual(entry.state, "sent")

    def test_wrong_access_key_blocks(self):
        entry = self._onboard(self._guest(), siba_error("60", "Não autenticado"))
        self.assertEqual(entry.state, "blocked")

    def test_transport_errors_are_retried_and_then_given_up(self):
        entry = self._onboard(self._guest())
        failure = siba.SibaTransportError("timeout")
        with trap_jobs() as trap, patch(POST, side_effect=failure):
            entry._siba_send_job()
            self.assertEqual(entry.state, "pending")
            trap.assert_enqueued_job(
                entry._siba_send_job, properties={"eta": RETRY_DELAYS[0] * 60}
            )
            for _attempt in RETRY_DELAYS:
                trap.perform_enqueued_jobs()
        self.assertEqual(entry.state, "error")
        self.assertEqual(entry.attempt_count, len(RETRY_DELAYS) + 1)

    def test_try_later_answer_is_retried(self):
        entry = self._onboard(self._guest())
        with trap_jobs() as trap, patch(POST, return_value=siba_error("71")):
            entry._siba_send_job()
            trap.assert_jobs_count(1)
        self.assertEqual(entry.state, "pending")

    def test_invalid_guest_data_is_rejected_before_sending(self):
        checkin = self._guest()
        entry = self._onboard(checkin)
        self.germany.write({"code": "ZZ", "code_alpha3": False})
        with patch(POST) as post:
            entry._siba_send_job()
        post.assert_not_called()
        self.assertEqual(entry.state, "error")
        # The message names the country that has no SIBA code.
        self.assertIn(self.germany.name, entry.message)

    # Configuration

    def test_missing_configuration_blocks_until_it_is_complete(self):
        self.pms_property1.write(
            {"siba_environment": "production", "siba_vat": "123456789"}
        )
        entry = self._onboard(self._guest(), siba_ok())
        self.assertEqual(entry.state, "blocked")
        missing = self.pms_property1._siba_missing_configuration()
        self.assertEqual(len(missing), 1)
        self.assertIn(missing[0], entry.message)
        with trap_jobs() as trap:
            self.pms_property1.siba_access_key = "secret"
            self.assertEqual(entry.state, "pending")
            with patch(POST, return_value=siba_ok()) as post:
                trap.perform_enqueued_jobs()
        self.assertEqual(entry.state, "sent")
        url, envelope = post.call_args.args
        self.assertEqual(url, siba.URLS["production"])
        self.assertIn(b"<ChaveAcesso>secret</ChaveAcesso>", envelope)
        self.assertIn(
            b"<Codigo_Unidade_Hoteleira>123456789<", entry.request_xml.encode()
        )

    def test_file_number_starts_again_after_the_maximum(self):
        self.pms_property1.sudo().write({"siba_file_number": siba.MAX_FILE_NUMBER})
        self.assertEqual(self.pms_property1._siba_next_file_number(), 1)
        self.assertEqual(self.pms_property1._siba_next_file_number(), 2)

    def test_deadline_counts_working_days(self):
        model = self.env["pms.siba.communication"]
        # Friday 4 December 2026 -> Wednesday 9 December 2026.
        self.assertEqual(
            model._add_working_days(date(2026, 12, 4), 3), date(2026, 12, 9)
        )
