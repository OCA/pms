# Copyright 2026 Commit [Sun]
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase

from ..tools.citizen_card import is_valid_citizen_card
from .common import TestPmsL10nPt


class TestCitizenCardNumber(TransactionCase):
    def test_valid_numbers(self):
        # The first one is the example of python-stdnum (stdnum.pt.cc).
        for number in ("00000000 0 ZZ4", "123456789ZZ1", "08765432-1 ab3"):
            with self.subTest(number=number):
                self.assertTrue(is_valid_citizen_card(number))

    def test_invalid_numbers(self):
        for number in (
            "00000000 0 ZZ3",  # wrong check digit
            "00000000 A ZZ4",  # letter in the civil number
            "12345678",  # civil number alone
            "",
            False,
        ):
            with self.subTest(number=number):
                self.assertFalse(is_valid_citizen_card(number))


class TestCitizenCardCategory(TestPmsL10nPt):
    def test_checkin_with_valid_citizen_card(self):
        checkin = self._guest(**self._portuguese_guest_vals())
        self.assertEqual(checkin.partner_id.id_numbers.category_id, self.citizen_card)

    def test_checkin_with_invalid_citizen_card(self):
        with self.assertRaises(ValidationError):
            self._guest(**self._portuguese_guest_vals(document_number="12345678 9 ZZ2"))

    def test_siba_document_types(self):
        ref = self.env.ref
        self.assertEqual(
            ref("pms_partner_identification.document_type_passport").siba_document_type,
            "P",
        )
        self.assertEqual(
            ref(
                "pms_partner_identification.document_type_national_id"
            ).siba_document_type,
            "B",
        )
        self.assertEqual(self.identity_card.siba_document_type, "B")
        self.assertEqual(
            ref("pms_l10n_pt.document_type_pt_residence_permit").siba_document_type,
            "O",
        )
