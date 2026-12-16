# Copyright 2026 Commit [Sun]
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
from odoo.exceptions import ValidationError

from ..models.pms_checkin_partner import (
    FOREIGN_MANDATORY_FIELDS,
    PORTUGUESE_MANDATORY_FIELDS,
)
from .common import TestPmsL10nPt


class TestCheckinRules(TestPmsL10nPt):
    def _mandatory_in_and_out_of_portugal(self, checkin):
        """Mandatory fields with the property in Portugal and in France.

        Other localizations installed in the same database may add their own
        fields in both cases: the difference is what this module asks."""
        in_portugal = set(checkin._checkin_mandatory_fields())
        self.pms_property1.country_id = self.env.ref("base.fr")
        elsewhere = set(checkin._checkin_mandatory_fields())
        self.pms_property1.country_id = self.portugal
        return in_portugal, elsewhere

    def test_foreign_guest_needs_the_siba_data(self):
        checkin = self._guest(**self._foreign_guest_vals(city=False))
        self.assertEqual(checkin.state, "draft")
        with self.assertRaises(ValidationError):
            checkin.action_on_board()
        checkin.city = "Berlin"
        self.assertEqual(checkin.state, "precheckin")
        in_portugal, _elsewhere = self._mandatory_in_and_out_of_portugal(checkin)
        self.assertLessEqual(set(FOREIGN_MANDATORY_FIELDS), in_portugal)

    def test_foreign_guest_needs_a_document(self):
        checkin = self._guest(
            **self._foreign_guest_vals(
                document_type=False, document_number=False, document_country_id=False
            )
        )
        self.assertEqual(checkin.state, "draft")

    def test_guest_without_nationality_is_handled_as_foreign(self):
        checkin = self._guest(**self._foreign_guest_vals(nationality_id=False))
        self.assertIn("document_number", checkin._checkin_mandatory_fields())
        self.assertEqual(checkin.state, "draft")

    def test_portuguese_guest_needs_name_and_residence(self):
        checkin = self._guest(firstname="Maria", nationality_id=self.portugal.id)
        in_portugal, elsewhere = self._mandatory_in_and_out_of_portugal(checkin)
        self.assertEqual(in_portugal, elsewhere | set(PORTUGUESE_MANDATORY_FIELDS))
        self.assertNotIn("document_number", in_portugal - elsewhere)
        self.assertNotIn("lastname", in_portugal - elsewhere)

    def test_property_outside_portugal_keeps_its_rules(self):
        checkin = self._guest(**self._foreign_guest_vals())
        in_portugal, elsewhere = self._mandatory_in_and_out_of_portugal(checkin)
        # Neither the core nor other localizations ask for the names.
        self.assertNotIn("firstname", elsewhere)
        self.assertNotIn("lastname", elsewhere)
        self.assertIn("lastname", in_portugal)
