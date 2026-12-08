# Copyright 2026 Commit [Sun]
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
"""SIBA (Portuguese guest registration) web service: bulletin XML and SOAP."""

import base64
import re
import unicodedata
from functools import lru_cache
from xml.sax.saxutils import escape

import requests
from lxml import etree

from odoo.tools.misc import file_path

URLS = {
    "test": "https://siba.ssi.gov.pt/bawsdev/boletinsalojamento.asmx",
    # The published WSDL announces http, the service must be called over https.
    "production": "https://siba.ssi.gov.pt/baws/boletinsalojamento.asmx",
}
# Public credentials of the SIBA test environment.
TEST_CREDENTIALS = ("121212121", "00", "999999999")
SOAP_ACTION = "http://sef.pt/EntregaBoletinsAlojamento"
SOAP_NS = "http://sef.pt/"
BAL_NS = "http://sef.pt/BAws"
# The error list comes back in a namespace that differs from the request one.
ERRORS_NS = "http://www.sef.pt/BAws"
TIMEOUT = (10, 60)
MAX_FILE_NUMBER = 99999
# SIBA return codes: wrong credentials, and an import aborted on their side.
CODE_AUTHENTICATION = "60"
CODE_TRY_LATER = "71"

# ISO alpha-2 codes that SIBA does not take as alpha-3.
COUNTRY_OVERRIDES = {"DE": "D", "XK": "RKS"}

HEADER_ORDER = (
    "Codigo_Unidade_Hoteleira",
    "Estabelecimento",
    "Nome",
    "Abreviatura",
    "Morada",
    "Localidade",
    "Codigo_Postal",
    "Zona_Postal",
    "Telefone",
    "Fax",
    "Nome_Contacto",
    "Email_Contacto",
)
BULLETIN_ORDER = (
    "Apelido",
    "Nome",
    "Nacionalidade",
    "Data_Nascimento",
    "Local_Nascimento",
    "Documento_Identificacao",
    "Pais_Emissor_Documento",
    "Tipo_Documento",
    "Data_Entrada",
    "Data_Saida",
    "Pais_Residencia_Origem",
    "Local_Residencia_Origem",
)

_NAME_CHARS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZÇÃÁÀÉÊÍÕÔÓÚ'- ")
_TEXT_CHARS = _NAME_CHARS | set("0123456789.,/º")
_SPECIAL = {
    "ß": "SS",
    "ẞ": "SS",
    "Æ": "AE",
    "Œ": "OE",
    "Ø": "O",
    "Ł": "L",
    "Đ": "D",
    "Ð": "D",
    "Þ": "TH",
}


class SibaTransportError(Exception):
    """SIBA could not be reached or did not answer as expected."""


def _transliterate(value, allowed):
    chars = []
    for char in (value or "").upper():
        if char in allowed:
            chars.append(char)
        elif char in _SPECIAL:
            chars.append(_SPECIAL[char])
        else:
            base = "".join(
                part for part in unicodedata.normalize("NFKD", char) if part in allowed
            )
            chars.append(base or " ")
    return re.sub(r"\s+", " ", "".join(chars)).strip()


def name_text(value, size):
    """A person name in the SIBA alphabet: A-Z, Portuguese accents, ' and -."""
    return _transliterate(value, _NAME_CHARS)[:size]


def free_text(value, size):
    """An address or place in the SIBA alphabet, digits allowed."""
    return _transliterate(value, _TEXT_CHARS)[:size]


def document_number(value):
    return re.sub(r"[^A-Z0-9]", "", (value or "").upper())[:16]


def phone_number(value):
    """Nine national digits: SIBA takes at most 10 characters."""
    digits = re.sub(r"\D", "", value or "")
    for prefix in ("00351", "351"):
        if digits.startswith(prefix) and len(digits) > 9:
            digits = digits[len(prefix) :]
            break
    return digits[:10]


def postal_code(value):
    """Split a Portuguese postal code (NNNN-NNN) in its two parts."""
    digits = re.sub(r"\D", "", value or "")
    return digits[:4], digits[4:7]


def country_code(country):
    """SIBA country code: ISO alpha-3, except the overrides."""
    if not country:
        return False
    if country.code in COUNTRY_OVERRIDES:
        return COUNTRY_OVERRIDES[country.code]
    return country.code_alpha3 or False


def date_value(day):
    return f"{day.isoformat()}T00:00:00" if day else False


@lru_cache(maxsize=1)
def _schema():
    with open(file_path("pms_l10n_pt/data/siba/bal.xsd"), "rb") as xsd:
        return etree.XMLSchema(etree.parse(xsd))


def _add_children(parent, values, order):
    for key in order:
        value = values.get(key)
        if value:
            etree.SubElement(parent, f"{{{BAL_NS}}}{key}").text = str(value)


def build_xml(header, bulletins, file_number, movement_date):
    """MovimentoBAL file: the establishment header, the bulletins and Envio."""
    root = etree.Element(f"{{{BAL_NS}}}MovimentoBAL", nsmap={None: BAL_NS})
    _add_children(
        etree.SubElement(root, f"{{{BAL_NS}}}Unidade_Hoteleira"),
        header,
        HEADER_ORDER,
    )
    for bulletin in bulletins:
        _add_children(
            etree.SubElement(root, f"{{{BAL_NS}}}Boletim_Alojamento"),
            bulletin,
            BULLETIN_ORDER,
        )
    envio = etree.SubElement(root, f"{{{BAL_NS}}}Envio")
    etree.SubElement(envio, f"{{{BAL_NS}}}Numero_Ficheiro").text = str(file_number)
    etree.SubElement(envio, f"{{{BAL_NS}}}Data_Movimento").text = date_value(
        movement_date
    )
    return etree.tostring(root, xml_declaration=True, encoding="utf-8")


def schema_errors(xml_bytes):
    """Messages of the bal.xsd validation, empty when the file is valid."""
    schema = _schema()
    if schema.validate(etree.fromstring(xml_bytes)):
        return []
    return [error.message for error in schema.error_log]


def soap_envelope(unit, establishment, access_key, xml_bytes):
    boletins = base64.b64encode(xml_bytes).decode()
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">'
        "<soap:Body>"
        f'<EntregaBoletinsAlojamento xmlns="{SOAP_NS}">'
        f"<UnidadeHoteleira>{escape(unit)}</UnidadeHoteleira>"
        f"<Estabelecimento>{int(establishment)}</Estabelecimento>"
        f"<ChaveAcesso>{escape(access_key)}</ChaveAcesso>"
        f"<Boletins>{boletins}</Boletins>"
        "</EntregaBoletinsAlojamento>"
        "</soap:Body>"
        "</soap:Envelope>"
    ).encode()


def post(url, envelope):
    """Send the envelope and return the response body."""
    try:
        response = requests.post(
            url,
            data=envelope,
            headers={
                "Content-Type": "text/xml; charset=utf-8",
                "SOAPAction": f'"{SOAP_ACTION}"',
            },
            timeout=TIMEOUT,
        )
    except requests.RequestException as error:
        raise SibaTransportError(str(error)) from error
    if response.status_code != 200:
        raise SibaTransportError(f"HTTP {response.status_code}: {response.text[:500]}")
    return response.content


def parse_response(content):
    """Return the SIBA errors as (line, code, description); none means accepted."""
    try:
        envelope = etree.fromstring(content)
    except etree.XMLSyntaxError as error:
        raise SibaTransportError(f"Unexpected response: {error}") from error
    result = envelope.find(f".//{{{SOAP_NS}}}EntregaBoletinsAlojamentoResult")
    if result is None:
        raise SibaTransportError("Unexpected response: no result element")
    text = (result.text or "").strip()
    if text == "0":
        return []
    try:
        errors = etree.fromstring(text.encode())
    except etree.XMLSyntaxError as error:
        raise SibaTransportError(f"Unexpected result: {text[:500]}") from error
    return [
        (
            item.findtext(f"{{{ERRORS_NS}}}Linha", default=""),
            item.findtext(f"{{{ERRORS_NS}}}Codigo_Retorno", default=""),
            item.findtext(f"{{{ERRORS_NS}}}Descricao", default=""),
        )
        for item in errors.iter(f"{{{ERRORS_NS}}}RetornoBA")
    ] or [("", "", text[:500])]
