# Copyright 2026 Commit [Sun]
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
from datetime import timedelta

from odoo import fields

from odoo.addons.pms.tests.common import TestPms

SOAP_RESULT = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">'
    "<soap:Body>"
    '<EntregaBoletinsAlojamentoResponse xmlns="http://sef.pt/">'
    "<EntregaBoletinsAlojamentoResult>{}</EntregaBoletinsAlojamentoResult>"
    "</EntregaBoletinsAlojamentoResponse>"
    "</soap:Body>"
    "</soap:Envelope>"
)
ERRORS = (
    '&lt;ErrosBA xmlns="http://www.sef.pt/BAws"&gt;'
    "&lt;RetornoBA&gt;&lt;Linha&gt;2&lt;/Linha&gt;"
    "&lt;Codigo_Retorno&gt;{code}&lt;/Codigo_Retorno&gt;"
    "&lt;Descricao&gt;{description}&lt;/Descricao&gt;&lt;/RetornoBA&gt;"
    "&lt;/ErrosBA&gt;"
)
POST = "odoo.addons.pms_l10n_pt.tools.siba.post"


def siba_ok():
    return SOAP_RESULT.format("0").encode()


def siba_error(code, description="Registo 2 - Erro"):
    return SOAP_RESULT.format(
        ERRORS.format(code=code, description=description)
    ).encode()


class TestPmsL10nPt(TestPms):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.today = fields.Date.today()
        cls.portugal = cls.env.ref("base.pt")
        cls.germany = cls.env.ref("base.de")
        cls.pms_property1.write(
            {
                "country_id": cls.portugal.id,
                "street": "Rua do Teste 1",
                "city": "Sagres",
                "zip": "8650-123",
                "phone": "+351 282 000 000",
                "tz": "Europe/Lisbon",
                "siba_enabled": True,
                "siba_contact_name": "Reception",
            }
        )
        cls.room_type1 = cls.env["pms.room.type"].create(
            {
                "pms_property_ids": [cls.pms_property1.id],
                "name": "Apartment",
                "default_code": "APT",
                "class_id": cls.room_type_class1.id,
            }
        )
        cls.room1 = cls.env["pms.room"].create(
            {
                "pms_property_id": cls.pms_property1.id,
                "name": "101",
                "room_type_id": cls.room_type1.id,
                "capacity": 2,
            }
        )
        cls.sale_channel_direct = cls.env["pms.sale.channel"].create(
            {"name": "Door", "channel_type": "direct"}
        )
        cls.host = cls.env["res.partner"].create({"name": "Booker"})
        cls.identity_card = cls.env.ref("pms_l10n_pt.document_type_identity_card")
        cls.citizen_card = cls.env.ref("pms_l10n_pt.document_type_pt_citizen_card")

    def _create_reservation(self, room_type=None, nights=2):
        return self.env["pms.reservation"].create(
            {
                "checkin": self.today,
                "checkout": self.today + timedelta(days=nights),
                "room_type_id": (room_type or self.room_type1).id,
                "partner_id": self.host.id,
                "adults": 1,
                "pms_property_id": self.pms_property1.id,
                "sale_channel_origin_id": self.sale_channel_direct.id,
            }
        )

    def _foreign_guest_vals(self, **changes):
        vals = {
            "firstname": "Jürgen",
            "lastname": "Müller",
            "nationality_id": self.germany.id,
            "birthdate_date": "1980-05-01",
            "document_type": self.identity_card.id,
            "document_number": "T22000129",
            "document_country_id": self.germany.id,
            "country_id": self.germany.id,
            "city": "Berlin",
            # Not needed by SIBA: they keep the guest complete when another
            # localization installed in the same database asks for them.
            "gender": "male",
            "street": "Hauptstraße 1",
            "zip": "10115",
        }
        vals.update(changes)
        return vals

    def _portuguese_guest_vals(self, **changes):
        vals = self._foreign_guest_vals(
            firstname="Maria",
            lastname="Silva",
            nationality_id=self.portugal.id,
            country_id=self.portugal.id,
            document_type=self.citizen_card.id,
            document_number="12345678 9 ZZ1",
            document_country_id=self.portugal.id,
            city="Lisboa",
            street="Rua Augusta 1",
            zip="1100-048",
        )
        vals.update(changes)
        return vals

    def _guest(self, reservation=None, **vals):
        reservation = reservation or self._create_reservation()
        checkin = reservation.checkin_partner_ids[:1]
        checkin.write(vals or self._foreign_guest_vals())
        return checkin
