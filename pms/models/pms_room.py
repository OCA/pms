# Copyright 2017  Alexandre Díaz
# Copyright 2017  Dario Lodeiros
# Copyright 2018  Pablo Quesada
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import str2bool


class PmsRoom(models.Model):
    """The rooms for lodging can be for sleeping, usually called rooms,
    and also for speeches (conference rooms), parking,
    relax with cafe con leche, spa...
    """

    _name = "pms.room"
    _description = "Property Room"
    _order = "sequence, room_type_id, name"
    _check_pms_properties_auto = True

    name = fields.Char(
        string="Room Name",
        help="Room Name",
        required=True,
    )
    active = fields.Boolean(help="Determines if room is active", default=True)
    sequence = fields.Integer(
        help="Field used to change the position of the rooms in tree view."
        "Changing the position changes the sequence",
        default=0,
    )
    assignment_sequence = fields.Integer(
        help="Order used to automatically assign rooms on reservations "
        "without a specific room preassigned (OTAs, web, etc.); "
        "rooms with lower values are assigned first. "
        "It is independent of the display order (sequence). "
        "By default it takes the same value as the sequence.",
        default=0,
    )
    pms_property_id = fields.Many2one(
        string="Property",
        help="Properties with access to the element;"
        " if not set, all properties can access",
        required=True,
        comodel_name="pms.property",
        index=True,
        ondelete="restrict",
    )
    room_type_id = fields.Many2one(
        string="Property Room Type",
        help="Unique room type for the rooms",
        required=True,
        comodel_name="pms.room.type",
        ondelete="restrict",
        index=True,
        check_pms_properties=True,
    )
    parent_id = fields.Many2one(
        string="Parent Room",
        help="Indicates that this room is a child of another room",
        comodel_name="pms.room",
        ondelete="restrict",
        index=True,
        check_pms_properties=True,
    )
    child_ids = fields.One2many(
        string="Child Rooms",
        help="Child rooms of the room",
        comodel_name="pms.room",
        inverse_name="parent_id",
        check_pms_properties=True,
    )
    ubication_id = fields.Many2one(
        string="Ubication",
        help="At which ubication the room is located.",
        comodel_name="pms.ubication",
        index=True,
        check_pms_properties=True,
    )
    capacity = fields.Integer(
        help="Number of places where anyone can sleep, adults or children"
    )
    children_capacity = fields.Integer(
        help="Number of places where only children can sleep, such as child "
        "bunk beds. Adults never occupy them, children occupy them only once "
        "the regular capacity is full",
        required=True,
        default=0,
    )
    extra_beds_allowed = fields.Integer(
        help="Number of extra beds allowed in room",
        required=True,
        default="0",
    )
    size_m2 = fields.Float(
        string="Size (m²)",
        help="Floor area of the room in square meters",
        digits=(16, 2),
    )
    room_amenity_ids = fields.Many2many(
        string="Room Amenities",
        help="List of amenities included in room",
        comodel_name="pms.amenity",
        relation="pms_room_amenity_rel",
        column1="room_id",
        column2="amenity_id",
        check_pms_properties=True,
    )
    is_shared_room = fields.Boolean(
        string="Is a Shared Room",
        help="allows you to reserve units " " smaller than the room itself (eg beds)",
        compute="_compute_is_shared_room",
        readonly=False,
        store=True,
    )
    description_sale = fields.Text(
        string="Sale Description",
        help="A description of the Product that you want to communicate to "
        " your customers. This description will be copied to every Sales "
        " Order, Delivery Order and Customer Invoice/Credit Note",
        translate=True,
    )

    short_name = fields.Char(
        help="Four character name, if not set, autocompletes with the first two "
        "letters of the room name and two incremental numbers",
    )
    address_is_independent = fields.Boolean(
        help="Indicates that the address of the room is independent of the property",
    )
    address_id = fields.Many2one(
        string="Address",
        help="Address of the room",
        comodel_name="res.partner",
        index=True,
        compute="_compute_address_id",
        store=True,
        ondelete="restrict",
    )
    street = fields.Char(
        related="address_id.street",
        readonly=False,
    )
    street2 = fields.Char(
        related="address_id.street2",
        readonly=False,
    )
    zip = fields.Char(
        related="address_id.zip",
        readonly=False,
    )
    city = fields.Char(
        related="address_id.city",
        readonly=False,
    )
    state_id = fields.Many2one(
        "res.country.state",
        related="address_id.state_id",
        string="State",
        ondelete="restrict",
        domain="[('country_id', '=?', country_id)]",
        readonly=False,
    )
    country_id = fields.Many2one(
        "res.country",
        related="address_id.country_id",
        string="Country",
        ondelete="restrict",
        readonly=False,
    )
    partner_latitude = fields.Float(
        string="Geo Latitude",
        related="address_id.partner_latitude",
        readonly=False,
        digits=(16, 5),
    )
    partner_longitude = fields.Float(
        string="Geo Longitude",
        related="address_id.partner_longitude",
        readonly=False,
        digits=(16, 5),
    )
    email = fields.Char(
        related="address_id.email",
        readonly=False,
    )
    email_formatted = fields.Char(
        "Formatted Email",
        compute="_compute_email_formatted",
        help='Format email address "Name <email@domain>"',
    )
    phone = fields.Char(
        related="address_id.phone",
        readonly=False,
    )
    mobile = fields.Char(
        related="address_id.mobile",
        readonly=False,
    )
    website = fields.Char(
        related="address_id.website",
        readonly=False,
    )
    image_1920 = fields.Image(
        related="address_id.image_1920",
        readonly=False,
        max_width=1920,
        max_height=1920,
    )

    _sql_constraints = [
        (
            "room_property_unique",
            "unique(name, pms_property_id)",
            "You cannot have more than one room "
            "with the same name in the same property",
        ),
        (
            "room_short_name_unique",
            "unique(short_name, pms_property_id)",
            "You cannot have more than one room "
            "with the same short name in the same property",
        ),
    ]

    @api.depends("child_ids")
    def _compute_is_shared_room(self):
        for record in self:
            record.is_shared_room = bool(record.child_ids)

    @api.depends("address_is_independent")
    def _compute_address_id(self):
        for record in self:
            if not record.address_is_independent:
                if record.address_id and record.address_id.active:
                    record.address_id.active = False
            if record.address_is_independent:
                if record.address_id and not record.address_id.active:
                    record.address_id.active = True
                elif not record.address_id:
                    record.address_id = (
                        self.env["res.partner"]
                        .with_context(avoid_document_restriction=True)
                        .create(
                            {
                                "name": record.name,
                                "type": "other",
                                "is_company": False,
                                "active": True,
                                "parent_id": record.pms_property_id.partner_id.id,
                            }
                        )
                    )

    @api.depends("name", "email")
    def _compute_email_formatted(self):
        for room in self.filtered("address_id"):
            room.email_formatted = (
                room.address_id.email_formatted() if room.address_id else False
            )

    def name_get(self):
        result = []
        for room in self:
            name = room.name
            if room.room_type_id:
                name += f" [{room.room_type_id.default_code}]"
            if room.room_amenity_ids:
                for amenity in room.room_amenity_ids:
                    if amenity.is_add_code_room_name:
                        name += f" {amenity.default_code}"
            result.append((room.id, name))
        return result

    @api.model
    def _name_search(
        self, name, args=None, operator="ilike", limit=100, name_get_uid=None
    ):
        args = args or []
        if name:
            amenity_domain = [
                ("room_amenity_ids.default_code", operator, name),
                ("room_amenity_ids.is_add_code_room_name", "=", True),
            ]
            domain = [
                "|",
                "|",
                ("name", operator, name),
                ("room_type_id.default_code", operator, name),
                "&",
                *amenity_domain,
            ]
        else:
            domain = []
        return self._search(domain + args, limit=limit, access_rights_uid=name_get_uid)

    # Constraints and onchanges
    @api.constrains("capacity")
    def _check_capacity(self):
        for record in self:
            if record.capacity < 1:
                raise ValidationError(
                    _(
                        "The capacity of the \
                        room must be greater than 0."
                    )
                )

    @api.constrains("is_shared_room")
    def _check_shared_room(self):
        for record in self:
            if record.is_shared_room and not record.child_ids:
                raise ValidationError(
                    _(
                        "The reservation units are required \
                        on shared rooms."
                    )
                )

    @api.model
    def _check_adults(self, reservation, service_line_ids=False):
        for line in reservation.reservation_line_ids:
            num_extra_beds = 0
            if service_line_ids:
                extra_beds = service_line_ids.filtered(
                    lambda x, line=line: x.date == line.date
                    and x.product_id.is_extra_bed is True
                )
                num_extra_beds = sum(extra_beds.mapped("day_qty")) if extra_beds else 0
            if line.room_id and not line.room_id.fits_occupancy(
                reservation.adults, reservation.children, num_extra_beds
            ):
                raise ValidationError(
                    _(
                        "Persons can't be higher than room capacity (%s)",
                        reservation.name,
                    )
                )

    @api.constrains("short_name")
    def _check_short_name(self):
        for record in self:
            if len(record.short_name) > 4:
                raise ValidationError(
                    _("The short name can't contain more than 4 characters")
                )

    # Fields whose change on a room shifts the room_type's effective
    # room count for one or more (property, room_type) pairs and so
    # invalidates ``pms.availability.real_avail`` for FUTURE dates.
    _PMS_AVAIL_RELEVANT_FIELDS = {
        "active",
        "room_type_id",
        "pms_property_id",
        "parent_id",
    }

    @api.model
    def _trigger_avail_recompute(self, property_ids, room_type_ids):
        if not property_ids or not room_type_ids:
            return
        self.env["pms.availability"]._recompute_real_avail_for_room_change(
            property_ids, room_type_ids
        )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name") and not vals.get("short_name"):
                if len(vals["name"]) > 4:
                    short_name = self.calculate_short_name(vals)
                    vals.update({"short_name": short_name})
                else:
                    vals.update({"short_name": vals["name"]})
            if "assignment_sequence" not in vals and "sequence" in vals:
                vals["assignment_sequence"] = vals["sequence"]
        records = super().create(vals_list)
        records._trigger_avail_recompute(
            records.mapped("pms_property_id").ids,
            records.mapped("room_type_id").ids,
        )
        return records

    def write(self, vals):
        if vals.get("name") and not vals.get("short_name"):
            if len(vals["name"]) > 4:
                short_name = self.calculate_short_name(vals)
                vals.update({"short_name": short_name})
            else:
                vals.update({"short_name": vals["name"]})
        relevant_change = bool(set(vals) & self._PMS_AVAIL_RELEVANT_FIELDS)
        old_property_ids = old_room_type_ids = []
        if relevant_change:
            old_property_ids = self.mapped("pms_property_id").ids
            old_room_type_ids = self.mapped("room_type_id").ids
        result = super().write(vals)
        if relevant_change:
            new_property_ids = self.mapped("pms_property_id").ids
            new_room_type_ids = self.mapped("room_type_id").ids
            # Union: a re-segmentation moves a room out of one type and
            # into another, so BOTH the old and new (property, type)
            # pairs need their future avail recomputed.
            self._trigger_avail_recompute(
                list(set(old_property_ids) | set(new_property_ids)),
                list(set(old_room_type_ids) | set(new_room_type_ids)),
            )
        return result

    def unlink(self):
        property_ids = self.mapped("pms_property_id").ids
        room_type_ids = self.mapped("room_type_id").ids
        result = super().unlink()
        self.env["pms.room"]._trigger_avail_recompute(property_ids, room_type_ids)
        return result

    def calculate_short_name(self, vals):
        short_name = vals["name"][:2].upper()
        pms_property_id = self.pms_property_id.id
        if vals.get("pms_property_id"):
            pms_property_id = vals["pms_property_id"]
        rooms = self.env["pms.room"].search([("pms_property_id", "=", pms_property_id)])
        same_name_rooms = rooms.filtered(
            lambda room: room.name[:2].upper() == short_name
        )
        numbers_name = [0]
        for room in same_name_rooms:
            if room.short_name and room.short_name[:2] == short_name:
                if all(character.isdigit() for character in room.short_name[2:4]):
                    numbers_name.append(int(room.short_name[2:4]))
        max_number = max(numbers_name) + 1
        if max_number < 10:
            max_number = str(max_number).zfill(2)
        short_name += str(max_number)
        return str(short_name)

    # Business methods

    def get_capacity(self, extra_bed=0):
        for record in self:
            if extra_bed > record.extra_beds_allowed:
                raise ValidationError(
                    _("Extra beds can't be greater than allowed beds for this room")
                )
            return record.capacity + extra_bed

    @api.model
    def _children_occupy_capacity(self):
        """Whether children take a place in the room.

        Off unless the property turns it on, which is how it worked until
        now: counting them refuses reservations that properties have been
        taking, so it is theirs to decide and not something an upgrade does.
        """
        return str2bool(
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("pms.children_occupy_capacity"),
            default=False,
        )

    def fits_occupancy(self, adults, children=0, extra_bed=0):
        """Whether the room can hold the given guests.

        Children sleep in the regular capacity as well, and only overflow
        into 'children_capacity' once it is full. Adults never occupy those
        places, so a room with free children places can still be full.

        Whether children take a place at all is up to the property, see
        _children_occupy_capacity.
        """
        self.ensure_one()
        capacity = self.get_capacity(extra_bed)
        if adults > capacity:
            return False
        if not self._children_occupy_capacity():
            return True
        return adults + children <= capacity + self.children_capacity
