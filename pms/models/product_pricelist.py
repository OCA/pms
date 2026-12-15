# Copyright 2017  Alexandre Díaz, Pablo Quesada, Darío Lodeiros
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
import logging

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class ProductPricelist(models.Model):
    """Before creating a 'daily' pricelist, you need to consider the following:
    A pricelist marked as daily is used as a daily rate plan for room types and
    therefore is related only with one property.
    """

    _inherit = "product.pricelist"
    _check_pms_properties_auto = True

    # Fields declaration
    pms_property_ids = fields.Many2many(
        string="Properties",
        help="Properties with access to the element;"
        " if not set, all properties can access",
        required=False,
        comodel_name="pms.property",
        relation="product_pricelist_pms_property_rel",
        column1="product_pricelist_id",
        column2="pms_property_id",
        ondelete="restrict",
        check_pms_properties=True,
    )
    company_id = fields.Many2one(
        string="Company",
        help="Company to which the pricelist belongs",
        index=True,
    )
    cancelation_rule_id = fields.Many2one(
        string="Cancelation Policy",
        help="Cancelation Policy included in the room",
        comodel_name="pms.cancelation.rule",
        index=True,
        check_pms_properties=True,
    )
    pricelist_type = fields.Selection(
        help="Pricelist types, it can be Daily Plan",
        default="daily",
        selection=[("daily", "Daily Plan")],
    )
    pms_sale_channel_ids = fields.Many2many(
        string="Available Channels",
        help="Sale channel for which the pricelist is included",
        comodel_name="pms.sale.channel",
        check_pms_properties=True,
    )
    availability_plan_id = fields.Many2one(
        string="Availability Plan",
        help="Availability Plan for which the pricelist is included",
        comodel_name="pms.availability.plan",
        ondelete="restrict",
        index=True,
        check_pms_properties=True,
    )
    item_ids = fields.One2many(
        string="Items",
        help="Items for which the pricelist is made up",
        check_pms_properties=True,
    )
    is_pms_available = fields.Boolean(
        string="Available in PMS",
        help="If the pricelist is available in the PMS",
        default=False,
    )
    occupancy_ids = fields.One2many(
        string="Occupancy Prices",
        help="How the price of each room type changes with the number of "
        "adults staying in it",
        comodel_name="pms.pricelist.occupancy",
        inverse_name="pricelist_id",
        check_pms_properties=True,
    )
    board_service_ids = fields.Many2many(
        string="Board Services",
        help="Board services sold with this pricelist. "
        "Without Room Only, every reservation must include one of them",
        comodel_name="product.template",
        relation="product_pricelist_board_service_rel",
        column1="pricelist_id",
        column2="product_tmpl_id",
        domain="[('is_board_service', '=', True)]",
        default=lambda self: self.env["product.template"]._room_only_board_service(),
    )
    default_board_service_id = fields.Many2one(
        string="Default Board Service",
        help="Board service of the reservations of this pricelist unless "
        "another one is chosen. If not set, Room Only",
        comodel_name="product.template",
        domain="[('id', 'in', board_service_ids), ('is_board_service', '=', True)]",
        ondelete="restrict",
    )

    def _get_applicable_rules_domain(self, products, date, **kwargs):
        domain = super()._get_applicable_rules_domain(products, date, **kwargs)
        consumption_date = kwargs.get("consumption_date")
        if consumption_date:
            domain.extend(
                [
                    "|",
                    ("date_start_consumption", "=", False),
                    ("date_start_consumption", "<=", consumption_date),
                    "|",
                    ("date_end_consumption", "=", False),
                    ("date_end_consumption", ">=", consumption_date),
                ]
            )
        if "pms_property_id" in kwargs:
            domain.extend(
                [
                    "|",
                    ("pms_property_ids", "=", False),
                    ("pms_property_ids", "in", [kwargs["pms_property_id"]]),
                ]
            )
        return domain

    # Rules covering many products: they do not stand for a room type deriving
    # its price, which only answers to the rules of its variant or product
    _PRICE_DERIVATION_GENERIC_RULES = ("2_product_category", "3_global")

    def _get_price_derivation_products(self, products):
        """The products that are room types deriving their price in the pricelist.

        One query per computation, whatever the number of products. It is the
        same whoever asks: the configuration is read as stored.
        """
        self.ensure_one()
        if products._name != "product.product":
            return products.browse()
        room_types = (
            self.env["pms.room.type"]
            .sudo()
            .with_context(active_test=False)
            .search(
                [
                    ("product_id", "in", products.ids),
                    ("price_base_room_type_id", "!=", False),
                ]
            )
        )
        return products.browse(room_types._get_price_derivation(self).product_id.ids)

    def _compute_price_rule(self, products, qty, uom=None, date=False, **kwargs):
        """Inherit the method to add the consumption date logic
        if consuption_date is passed as a parameter in kwargs
        fork the method to get the items to apply the rules
        """
        consumption_date = kwargs.get("consumption_date")
        if not consumption_date:
            return super()._compute_price_rule(
                products, qty, uom=uom, date=date, **kwargs
            )
        self.ensure_one()
        if not products:
            return {}

        if not date:
            # Used to fetch pricelist rules and currency rates
            date = fields.Datetime.now()

        pms_property_id = kwargs.get("pms_property_id")
        if not pms_property_id:
            raise ValidationError(_("Property is required in pms context"))

        # Fetch all rules potentially matching specified products/templates/categories
        # and date
        rules = self._get_applicable_rules(products, date, **kwargs)
        derived_products = self._get_price_derivation_products(products)

        results = {}
        for product in products:
            suitable_rule = self.env["product.pricelist.item"]

            product_uom = product.uom_id
            target_uom = (
                uom or product_uom
            )  # If no uom is specified, fall back on the product uom

            # Compute quantity in product uom because pricelist rules are specified
            # w.r.t product default UoM (min_quantity, price_surchage, ...)
            if target_uom != product_uom:
                qty_in_product_uom = target_uom._compute_quantity(
                    qty, product_uom, raise_if_failure=False
                )
            else:
                qty_in_product_uom = qty

            for rule in rules:
                if (
                    product in derived_products
                    and rule.applied_on in self._PRICE_DERIVATION_GENERIC_RULES
                ):
                    # A room type deriving its price in this pricelist only
                    # answers to the rules set for it: the generic ones are
                    # for the products with no price of their own
                    continue
                if rule._is_applicable_for(product, qty_in_product_uom):
                    suitable_rule = rule
                    break

            kwargs["pricelist"] = self
            price = suitable_rule._compute_consumption_price(
                product=product,
                quantity=qty,
                uom=target_uom,
                date=date,
                currency=self.currency_id,
                **kwargs,
            )
            results[product.id] = (price, suitable_rule.id)

        return results

    def _is_pms_usable(self, pms_property):
        """Return whether the pricelist can be used in the given property.

        It must be available in the PMS and not restricted to other
        properties. Without a property (e.g. not chosen yet in a form)
        only the PMS availability is checked. An empty recordset is
        never usable.
        """
        return bool(
            self.is_pms_available
            and (
                not pms_property
                or not self.pms_property_ids
                or pms_property in self.pms_property_ids
            )
        )

    @api.constrains("is_pms_available", "board_service_ids", "default_board_service_id")
    def _check_default_board_service(self):
        room_only = self.env["product.template"]._room_only_board_service()
        for record in self.filtered("is_pms_available"):
            default = record.default_board_service_id
            if default == room_only:
                raise ValidationError(
                    _(
                        "Room Only can't be the default board service, "
                        "leave the default empty instead"
                    )
                )
            if default and default not in record.board_service_ids:
                raise ValidationError(
                    _(
                        "The default board service of %s must be one of "
                        "its board services"
                    )
                    % record.name
                )
            if not default and room_only not in record.board_service_ids:
                raise ValidationError(
                    _(
                        "%s doesn't sell Room Only, so it needs a "
                        "default board service"
                    )
                    % record.name
                )

    def _get_available_board_services(self, pms_property, checkin, checkout):
        """Board services this pricelist sells for a stay in a property: its
        own ones, less the ones its availability plan closes on any night"""
        self.ensure_one()
        board_services = self.board_service_ids.filtered(
            lambda board: not board.pms_property_ids
            or pms_property in board.pms_property_ids
        )
        if self.availability_plan_id and checkin and checkout:
            board_services -= self.env[
                "pms.availability.plan.board.rule"
            ]._get_closed_board_services(
                self.availability_plan_id.id, pms_property.id, checkin, checkout
            )
        return board_services

    @api.constrains("is_pms_available", "availability_plan_id")
    def _check_is_pms_available(self):
        for record in self:
            if record.is_pms_available and not record.availability_plan_id:
                raise ValidationError(
                    _(
                        "If the pricelist is available in the PMS, "
                        "you must select an availability plan"
                    )
                )

    # Action methods
    # Constraints and onchanges
    # @api.constrains("pricelist_type", "pms_property_ids")
    # def _check_pricelist_type_property_ids(self):
    #     for record in self:
    #         if record.pricelist_type == "daily" and len(record.pms_property_ids) != 1:
    #             raise ValidationError(
    #                 _(
    #                     "A daily pricelist is used as a daily Rate Plan "
    #                     "for room types and therefore must be related with "
    #                     "one and only one property."
    #                 )
    #             )

    #         if record.pricelist_type == "daily" and len(record.pms_property_ids) == 1:
    #             pms_property_id = (
    #                 self.env["pms.property"].search(
    #                     [("default_pricelist_id", "=", record.id)]
    #                 )
    #                 or None
    #             )
    #             if pms_property_id and pms_property_id != record.pms_property_ids:
    #                 raise ValidationError(
    #                     _("Relationship mismatch.")
    #                     + " "
    #                     + _(
    #                         "This pricelist is used as default in a "
    #                         "different property."
    #                     )
    #                 )

    def open_massive_changes_wizard(self):
        if self.ensure_one():
            return {
                "view_type": "form",
                "view_mode": "form",
                "name": "Massive changes on Pricelist: " + self.name,
                "res_model": "pms.massive.changes.wizard",
                "target": "new",
                "type": "ir.actions.act_window",
                "context": {
                    "pricelist_id": self.id,
                },
            }
