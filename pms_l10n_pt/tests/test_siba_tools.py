# Copyright 2026 Commit [Sun]
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
from datetime import date

from odoo.tests.common import TransactionCase

from ..tools import siba
from .common import siba_error, siba_ok

HEADER = {
    "Codigo_Unidade_Hoteleira": "121212121",
    "Estabelecimento": "00",
    "Nome": "HOTEL TESTE",
    "Abreviatura": "TESTE",
    "Morada": "RUA DO TESTE 1",
    "Localidade": "SAGRES",
    "Codigo_Postal": "8650",
    "Zona_Postal": "123",
    "Telefone": "282000000",
    "Fax": "282000000",
    "Nome_Contacto": "RECEPCAO",
}
BULLETIN = {
    "Apelido": "MULLER",
    "Nome": "JURGEN",
    "Nacionalidade": "D",
    "Data_Nascimento": "1980-05-01T00:00:00",
    "Documento_Identificacao": "T22000129",
    "Pais_Emissor_Documento": "D",
    "Tipo_Documento": "B",
    "Data_Entrada": "2026-12-01T00:00:00",
    "Pais_Residencia_Origem": "D",
    "Local_Residencia_Origem": "BERLIN",
}


class TestSibaTools(TransactionCase):
    def test_names_in_the_siba_alphabet(self):
        self.assertEqual(
            siba.name_text("Müller-Lüdenscheidt", 40), "MULLER-LUDENSCHEIDT"
        )
        self.assertEqual(siba.name_text("João Gonçalves", 40), "JOÃO GONÇALVES")
        self.assertEqual(siba.name_text("Søren Æbeløe", 40), "SOREN AEBELOE")
        self.assertEqual(siba.name_text("O'Neil  Straße", 40), "O'NEIL STRASSE")
        self.assertEqual(siba.name_text("Anna2", 40), "ANNA")
        self.assertEqual(siba.name_text("Ἀλέξανδρος", 40), "")
        self.assertEqual(len(siba.name_text("A" * 50, 40)), 40)

    def test_free_text_keeps_digits(self):
        self.assertEqual(siba.free_text("Rua Nova, 12-1º", 40), "RUA NOVA, 12-1º")

    def test_document_number(self):
        self.assertEqual(siba.document_number("ab 123.456-7"), "AB1234567")
        self.assertEqual(len(siba.document_number("X" * 20)), 16)

    def test_phone_and_postal_code(self):
        self.assertEqual(siba.phone_number("+351 282 000 000"), "282000000")
        self.assertEqual(siba.phone_number("00351282000000"), "282000000")
        self.assertEqual(siba.postal_code("8650-123"), ("8650", "123"))

    def test_country_codes(self):
        ref = self.env.ref
        self.assertEqual(siba.country_code(ref("base.de")), "D")
        self.assertEqual(siba.country_code(ref("base.pt")), "PRT")
        self.assertEqual(siba.country_code(ref("base.fr")), "FRA")
        kosovo = self.env["res.country"].search([("code", "=", "XK")])
        if kosovo:
            self.assertEqual(siba.country_code(kosovo), "RKS")
        self.assertFalse(siba.country_code(self.env["res.country"]))

    def test_xml_follows_the_schema(self):
        xml = siba.build_xml(HEADER, [BULLETIN], 7, date(2026, 12, 1))
        self.assertEqual(siba.schema_errors(xml), [])
        self.assertIn(b"<Numero_Ficheiro>7</Numero_Ficheiro>", xml)

    def test_xml_without_a_mandatory_field(self):
        bulletin = dict(BULLETIN, Apelido=False)
        xml = siba.build_xml(HEADER, [bulletin], 7, date(2026, 12, 1))
        self.assertTrue(siba.schema_errors(xml))

    def test_envelope(self):
        envelope = siba.soap_envelope("121212121", "00", "9<9", b"<x/>")
        self.assertIn(b"<Estabelecimento>0</Estabelecimento>", envelope)
        self.assertIn(b"<ChaveAcesso>9&lt;9</ChaveAcesso>", envelope)
        self.assertIn(b"<Boletins>PHgvPg==</Boletins>", envelope)

    def test_parse_responses(self):
        self.assertEqual(siba.parse_response(siba_ok()), [])
        self.assertEqual(
            siba.parse_response(siba_error("42", "Registo 2 - Data futura")),
            [("2", "42", "Registo 2 - Data futura")],
        )
        with self.assertRaises(siba.SibaTransportError):
            siba.parse_response(b"<html>Bad gateway</html>")
        with self.assertRaises(siba.SibaTransportError):
            siba.parse_response(b"not xml")
