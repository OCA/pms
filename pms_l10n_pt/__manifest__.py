# Copyright 2026 Commit [Sun]
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
{
    "name": "PMS Portuguese Localization",
    "summary": "Portuguese check-in rules, identity documents and SIBA bulletins",
    "version": "16.0.1.0.0",
    "development_status": "Alpha",
    "category": "Localization",
    "website": "https://github.com/OCA/pms",
    "author": "Commit [Sun], Odoo Community Association (OCA)",
    "license": "AGPL-3",
    "depends": [
        "pms",
        "pms_partner_identification",
        "base_iso3166",
        "queue_job",
    ],
    "data": [
        "security/ir.model.access.csv",
        "security/pms_l10n_pt_security.xml",
        "data/res_partner_id_category_data.xml",
        "data/queue_job_data.xml",
        "views/pms_property_views.xml",
        "views/pms_siba_communication_views.xml",
        "views/res_partner_id_category_views.xml",
    ],
    "installable": True,
}
