import base64
import datetime
import xml.etree.ElementTree as ET
from decimal import Decimal
from unittest.mock import patch

from freezegun import freeze_time
from lxml import etree

from odoo.exceptions import ValidationError
from odoo.modules.module import get_module_resource

from ..wizards.ine_content_checks import check_survey_content
from ..wizards.wizard_ine import INE_APARTMENT_TYPES
from .common import TestPms


@freeze_time("2021-02-01")
class TestWizardINE(TestPms):
    def setUp(self):
        super().setUp()

        self.sale_channel_direct1 = self.env["pms.sale.channel"].create(
            {
                "name": "Door",
                "channel_type": "direct",
            }
        )

        # number of seats established in the property
        self.pms_property1.ine_seats = 50

        # create room types
        self.room_type = self.env["pms.room.type"].create(
            {
                "name": "Room type test",
                "default_code": "DBL_Test",
                "class_id": self.room_type_class1.id,
            }
        )
        # create rooms
        self.room_double_1 = self.env["pms.room"].create(
            {
                "pms_property_id": self.pms_property1.id,
                "name": "Room test 1",
                "room_type_id": self.room_type.id,
                "capacity": 2,
            }
        )
        self.room_double_2 = self.env["pms.room"].create(
            {
                "pms_property_id": self.pms_property1.id,
                "name": "Room test 2",
                "room_type_id": self.room_type.id,
                "capacity": 2,
            }
        )
        self.room_double_3 = self.env["pms.room"].create(
            {
                "pms_property_id": self.pms_property1.id,
                "name": "Room test 3",
                "room_type_id": self.room_type.id,
                "capacity": 2,
            }
        )
        self.room_single_1 = self.env["pms.room"].create(
            {
                "pms_property_id": self.pms_property1.id,
                "name": "Room test 4",
                "room_type_id": self.room_type.id,
                "capacity": 1,
                "extra_beds_allowed": 1,
            }
        )
        self.room_triple1 = self.env["pms.room"].create(
            {
                "pms_property_id": self.pms_property1.id,
                "name": "Room test 5",
                "room_type_id": self.room_type.id,
                "capacity": 3,
            }
        )
        # room other property
        self.room_double_property_2 = self.env["pms.room"].create(
            {
                "pms_property_id": self.pms_property2.id,
                "name": "Room test, property 2",
                "room_type_id": self.room_type.id,
                "capacity": 2,
            }
        )

        # create document category
        self.id_category_passport = self.env["res.partner.id_category"].create(
            {
                "name": "Passport",
                "code": "P",
                "active": True,
            }
        )
        # get records of russia, italy and afghanistan
        self.country_russia = self.env["res.country"].search([("code", "=", "RU")])
        self.country_russia.ensure_one()
        self.country_italy = self.env["res.country"].search([("code", "=", "IT")])
        self.country_italy.ensure_one()
        self.country_afghanistan = self.env["res.country"].search([("code", "=", "AF")])
        self.country_afghanistan.ensure_one()

    def ideal_scenario(self):
        # Create partner 1 (italy)
        self.partner_1 = self.env["res.partner"].create(
            {
                "firstname": "partner1",
                "country_id": self.country_italy.id,
                "nationality_id": self.country_italy.id,
                "birthdate_date": "2000-06-25",
                "gender": "male",
            }
        )
        self.env["res.partner.id_number"].create(
            {
                "category_id": self.id_category_passport.id,
                "name": "55103354T",
                "valid_from": datetime.date.today(),
                "partner_id": self.partner_1.id,
                "country_id": self.country_italy.id,
            }
        )

        # Create partner 2 (russia)
        self.partner_2 = self.env["res.partner"].create(
            {
                "firstname": "partner2",
                "country_id": self.country_russia.id,
                "nationality_id": self.country_russia.id,
                "birthdate_date": "2000-06-25",
                "gender": "male",
            }
        )
        self.env["res.partner.id_number"].create(
            {
                "category_id": self.id_category_passport.id,
                "name": "45437298Q",
                "valid_from": datetime.date.today(),
                "partner_id": self.partner_2.id,
                "country_id": self.country_russia.id,
            }
        )
        # Create partner 3 (italy)
        self.partner_3 = self.env["res.partner"].create(
            {
                "firstname": "partner3",
                "country_id": self.country_italy.id,
                "nationality_id": self.country_italy.id,
                "birthdate_date": "2000-06-25",
                "gender": "male",
            }
        )
        self.env["res.partner.id_number"].create(
            {
                "category_id": self.id_category_passport.id,
                "name": "81534086Y",
                "valid_from": datetime.date.today(),
                "partner_id": self.partner_3.id,
                "country_id": self.country_italy.id,
            }
        )
        # Create partner 4 (italy)
        self.partner_4 = self.env["res.partner"].create(
            {
                "firstname": "partner4",
                "country_id": self.country_italy.id,
                "nationality_id": self.country_italy.id,
                "birthdate_date": "2000-06-25",
                "gender": "male",
            }
        )
        self.env["res.partner.id_number"].create(
            {
                "category_id": self.id_category_passport.id,
                "name": "00807643K",
                "valid_from": datetime.date.today(),
                "partner_id": self.partner_4.id,
                "country_id": self.country_italy.id,
            }
        )
        # Create partner 5 (afghanistan)
        self.partner_5 = self.env["res.partner"].create(
            {
                "firstname": "partner5",
                "country_id": self.country_afghanistan.id,
                "nationality_id": self.country_afghanistan.id,
                "birthdate_date": "2000-06-25",
                "gender": "male",
            }
        )
        self.env["res.partner.id_number"].create(
            {
                "category_id": self.id_category_passport.id,
                "name": "54564399G",
                "valid_from": datetime.date.today(),
                "partner_id": self.partner_5.id,
                "country_id": self.country_afghanistan.id,
            }
        )
        # Create partner 6 (afghanistan)
        self.partner_6 = self.env["res.partner"].create(
            {
                "firstname": "partner6",
                "country_id": self.country_afghanistan.id,
                "nationality_id": self.country_afghanistan.id,
                "birthdate_date": "2000-06-25",
                "gender": "male",
            }
        )
        self.env["res.partner.id_number"].create(
            {
                "category_id": self.id_category_passport.id,
                "name": "39854152M",
                "valid_from": datetime.date.today(),
                "partner_id": self.partner_6.id,
                "country_id": self.country_afghanistan.id,
            }
        )
        # Create partner 7 (afghanistan)
        self.partner_7 = self.env["res.partner"].create(
            {
                "firstname": "partner7",
                "country_id": self.country_afghanistan.id,
                "nationality_id": self.country_afghanistan.id,
                "birthdate_date": "2000-06-25",
                "gender": "male",
            }
        )
        self.env["res.partner.id_number"].create(
            {
                "category_id": self.id_category_passport.id,
                "name": "39854152O",
                "valid_from": datetime.date.today(),
                "partner_id": self.partner_7.id,
                "country_id": self.country_afghanistan.id,
            }
        )

        # Create reservation 1
        self.reservation_1 = self.env["pms.reservation"].create(
            {
                "checkin": datetime.date.today(),
                "checkout": datetime.date.today() + datetime.timedelta(days=1),
                "preferred_room_id": self.room_double_1.id,
                "partner_id": self.partner_1.id,
                "adults": 2,
                "pms_property_id": self.pms_property1.id,
                "sale_channel_origin_id": self.sale_channel_direct1.id,
            }
        )
        self.checkin1 = self.env["pms.checkin.partner"].create(
            {
                "partner_id": self.partner_1.id,
                "reservation_id": self.reservation_1.id,
                "street": "Test street 1",
                "city": "Test city",
                "zip": "08001",
            }
        )

        self.checkin2 = self.env["pms.checkin.partner"].create(
            {
                "partner_id": self.partner_2.id,
                "reservation_id": self.reservation_1.id,
                "street": "Test street 1",
                "city": "Test city",
                "zip": "08001",
            }
        )
        # Create reservation 2
        self.reservation_2 = self.env["pms.reservation"].create(
            {
                "checkin": datetime.date.today() + datetime.timedelta(days=1),
                "checkout": datetime.date.today() + datetime.timedelta(days=2),
                "preferred_room_id": self.room_triple1.id,
                "partner_id": self.partner_3.id,
                "adults": 2,
                "pms_property_id": self.pms_property1.id,
                "sale_channel_origin_id": self.sale_channel_direct1.id,
            }
        )
        self.checkin3 = self.env["pms.checkin.partner"].create(
            {
                "partner_id": self.partner_3.id,
                "reservation_id": self.reservation_2.id,
                "street": "Test street 1",
                "city": "Test city",
                "zip": "08001",
            }
        )
        self.checkin4 = self.env["pms.checkin.partner"].create(
            {
                "partner_id": self.partner_4.id,
                "reservation_id": self.reservation_2.id,
                "street": "Test street 1",
                "city": "Test city",
                "zip": "08001",
            }
        )
        # Create reservation 3
        self.reservation_3 = self.env["pms.reservation"].create(
            {
                "checkin": datetime.date.today() + datetime.timedelta(days=1),
                "checkout": datetime.date.today() + datetime.timedelta(days=3),
                "preferred_room_id": self.room_double_2.id,
                "partner_id": self.partner_5.id,
                "adults": 1,
                "pms_property_id": self.pms_property1.id,
                "sale_channel_origin_id": self.sale_channel_direct1.id,
            }
        )
        self.checkin5 = self.env["pms.checkin.partner"].create(
            {
                "partner_id": self.partner_5.id,
                "reservation_id": self.reservation_3.id,
                "street": "Test street 1",
                "city": "Test city",
                "zip": "08001",
            }
        )
        # Create reservation property 2
        self.reservation_property_2 = self.env["pms.reservation"].create(
            {
                "checkin": datetime.date.today() + datetime.timedelta(days=1),
                "checkout": datetime.date.today() + datetime.timedelta(days=3),
                "preferred_room_id": self.room_double_property_2.id,
                "partner_id": self.partner_5.id,
                "adults": 1,
                "pms_property_id": self.pms_property2.id,
                "sale_channel_origin_id": self.sale_channel_direct1.id,
            }
        )
        self.checkin5_other_property = self.env["pms.checkin.partner"].create(
            {
                "partner_id": self.partner_5.id,
                "reservation_id": self.reservation_property_2.id,
                "street": "Test street 1",
                "city": "Test city",
                "zip": "08001",
            }
        )

        # Create extra bed service
        product_extra_bed = self.env["product.product"].create(
            {
                "name": "Product test",
                "is_extra_bed": True,
                "consumed_on": "before",
                "per_day": True,
            }
        )
        vals_service_extra_bed = {
            "is_board_service": False,
            "product_id": product_extra_bed.id,
        }
        # Create reservation 4
        self.reservation_4 = self.env["pms.reservation"].create(
            {
                "checkin": datetime.date.today() + datetime.timedelta(days=1),
                "checkout": datetime.date.today() + datetime.timedelta(days=3),
                "preferred_room_id": self.room_single_1.id,
                "partner_id": self.partner_6.id,
                "adults": 2,
                "pms_property_id": self.pms_property1.id,
                "service_ids": [(0, 0, vals_service_extra_bed)],
                "sale_channel_origin_id": self.sale_channel_direct1.id,
            }
        )
        self.checkin6 = self.env["pms.checkin.partner"].create(
            {
                "partner_id": self.partner_6.id,
                "reservation_id": self.reservation_4.id,
                "street": "Test street 1",
                "city": "Test city",
                "zip": "08001",
            }
        )

        self.checkin7 = self.env["pms.checkin.partner"].create(
            {
                "partner_id": self.partner_7.id,
                "reservation_id": self.reservation_4.id,
                "street": "Test street 1",
                "city": "Test city",
                "zip": "08001",
            }
        )
        # checkin partners on board
        self.checkin1.action_on_board()
        self.checkin2.action_on_board()
        with freeze_time("2021-02-02"):
            self.checkin3.action_on_board()
            self.checkin4.action_on_board()
            self.checkin5.action_on_board()
            self.checkin6.action_on_board()
            self.checkin7.action_on_board()

        # set prices for nights
        self.reservation_1.reservation_line_ids[0].price = 25.0
        self.reservation_2.reservation_line_ids[0].price = 21.0
        self.reservation_3.reservation_line_ids[0].price = 25.0
        self.reservation_3.reservation_line_ids[1].price = 25.0
        self.reservation_4.reservation_line_ids[0].price = 21.50
        self.reservation_4.reservation_line_ids[1].price = 21.50

    def pending_checkins_scenario(self):
        # Create 3 checkin partners from russia
        self.partner_russia_1 = self.env["res.partner"].create(
            {
                "firstname": "partner1",
                "country_id": self.country_russia.id,
                "nationality_id": self.country_russia.id,
                "birthdate_date": "2000-06-25",
                "gender": "male",
                "street": "Test street 1",
                "city": "Test city",
                "zip": "08001",
            }
        )
        self.partner_russia_2 = self.env["res.partner"].create(
            {
                "firstname": "partner2",
                "country_id": self.country_russia.id,
                "nationality_id": self.country_russia.id,
                "birthdate_date": "2000-06-25",
                "gender": "male",
                "street": "Test street 1",
                "city": "Test city",
                "zip": "08001",
            }
        )
        self.partner_russia_3 = self.env["res.partner"].create(
            {
                "firstname": "partner3",
                "country_id": self.country_russia.id,
                "nationality_id": self.country_russia.id,
                "birthdate_date": "2000-06-25",
                "gender": "male",
                "street": "Test street 1",
                "city": "Test city",
                "zip": "08001",
            }
        )
        # Create document for 3 checkin partners (russia)
        self.env["res.partner.id_number"].create(
            {
                "category_id": self.id_category_passport.id,
                "name": "15103354T",
                "valid_from": datetime.date.today(),
                "partner_id": self.partner_russia_1.id,
                "country_id": self.country_russia.id,
            }
        )
        self.env["res.partner.id_number"].create(
            {
                "category_id": self.id_category_passport.id,
                "name": "25103354T",
                "valid_from": datetime.date.today(),
                "partner_id": self.partner_russia_2.id,
                "country_id": self.country_russia.id,
            }
        )
        self.env["res.partner.id_number"].create(
            {
                "category_id": self.id_category_passport.id,
                "name": "35103354T",
                "valid_from": datetime.date.today(),
                "partner_id": self.partner_russia_3.id,
                "country_id": self.country_russia.id,
            }
        )

        # Create 3 reservations
        self.reservation_1 = self.env["pms.reservation"].create(
            {
                "checkin": datetime.date.today(),
                "checkout": datetime.date.today() + datetime.timedelta(days=1),
                "preferred_room_id": self.room_double_1.id,
                "partner_id": self.partner_russia_1.id,
                "adults": 2,
                "pms_property_id": self.pms_property1.id,
                "sale_channel_origin_id": self.sale_channel_direct1.id,
            }
        )
        self.reservation_2 = self.env["pms.reservation"].create(
            {
                "checkin": datetime.date.today() + datetime.timedelta(days=1),
                "checkout": datetime.date.today() + datetime.timedelta(days=2),
                "preferred_room_id": self.room_double_2.id,
                "partner_id": self.partner_russia_2.id,
                "adults": 2,
                "pms_property_id": self.pms_property1.id,
                "sale_channel_origin_id": self.sale_channel_direct1.id,
            }
        )
        self.reservation_3 = self.env["pms.reservation"].create(
            {
                "checkin": datetime.date.today() + datetime.timedelta(days=1),
                "checkout": datetime.date.today() + datetime.timedelta(days=3),
                "preferred_room_id": self.room_double_3.id,
                "partner_id": self.partner_russia_3.id,
                "adults": 2,
                "pms_property_id": self.pms_property1.id,
                "sale_channel_origin_id": self.sale_channel_direct1.id,
            }
        )
        # Create 3 checkin partners (1 russian -> r1, 2 russian -> r3 )
        self.checkin_partner_r1_1 = self.env["pms.checkin.partner"].create(
            {
                "partner_id": self.partner_russia_1.id,
                "reservation_id": self.reservation_1.id,
            }
        )
        self.checkin_partner_r3_1 = self.env["pms.checkin.partner"].create(
            {
                "partner_id": self.partner_russia_2.id,
                "reservation_id": self.reservation_3.id,
            }
        )
        self.checkin_partner_r3_2 = self.env["pms.checkin.partner"].create(
            {
                "partner_id": self.partner_russia_3.id,
                "reservation_id": self.reservation_3.id,
            }
        )
        # checkin partners on board
        self.checkin_partner_r1_1.action_on_board()
        with freeze_time("2021-02-02"):
            self.checkin_partner_r3_1.action_on_board()
            self.checkin_partner_r3_2.action_on_board()

    def test_room_type_num_by_date(self):
        """
        +============================+==============+==============+=============+
        |                            |      01      |      02      |     03      |
        +============================+==============+==============+=============+
        | r1  2 adults               | DOUBLE ROOM  |              |             |
        | r2  2 adults               |              | TRIPLE ROOM  |             |
        | r3  1 adult                |              | DOUBLE ROOM  | DOUBLE ROOM |
        | r4  2 adults (1 extra bed) |              | SINGLE ROOM  | SINGLE ROOM |
        +============================+==============+==============+=============+
        | double rooms (use double)  |      1       |      0       |      0      |
        +============================+==============+==============+=============+
        | double rooms (use single)  |      0       |      1       |      1      |
        +============================+==============+==============+=============+
        | other rooms                |      0       |      2       |      1      |
        +============================+==============+==============+=============+
        | extra beds                 |      0       |      1       |      1      |
        +============================+==============+==============+=============+
        """
        # ARRANGE
        self.ideal_scenario()
        start_date = datetime.date(2021, 2, 1)
        second_date = datetime.date(2021, 2, 2)
        end_date = datetime.date(2021, 2, 3)

        expected_result = {
            start_date: {
                "double_rooms_double_use": 1,
                "double_rooms_single_use": 0,
                "other_rooms": 0,
                "extra_beds": 0,
            },
            second_date: {
                "double_rooms_double_use": 0,
                "double_rooms_single_use": 1,
                "other_rooms": 2,
                "extra_beds": 1,
            },
            end_date: {
                "double_rooms_double_use": 0,
                "double_rooms_single_use": 1,
                "other_rooms": 1,
                "extra_beds": 1,
            },
        }

        # ACT
        rooms = self.env["pms.ine.wizard"].ine_rooms(
            start_date, end_date, self.pms_property1
        )
        # ASSERT
        self.assertDictEqual(rooms, expected_result)

    def test_room_type_num_by_date_departure_delayed(self):
        """A reservation whose check-out is not marked yet keeps its room.

        Its guests are still counted as lodged, so the room has to be
        reported too, or the rooms and guests of that night do not match.
        """
        # ARRANGE
        self.ideal_scenario()
        start_date = datetime.date(2021, 2, 1)
        self.reservation_1.state = "departure_delayed"

        # ACT
        rooms = self.env["pms.ine.wizard"].ine_rooms(
            start_date, start_date, self.pms_property1
        )

        # ASSERT
        self.assertEqual(rooms[start_date]["double_rooms_double_use"], 1)

    def test_arrivals_departures_pernoctations_by_date(self):
        """
        +====================+==============+==============+=============+=============+
        |                    |      01      |      02      |     03      |   04        |
        +====================+==============+==============+=============+=============+
        | r1  2 adults       | italy,russia | italy,russia |             |             |
        +--------------------+--------------+--------------+-------------+-------------+
        | r2  2 adults       |              | italy,italy  | italy,italy |             |
        +--------------------+--------------+--------------+-------------+-------------+
        | r3  1 adult        |              | afghanistan  | afghanistan | afghanistan |
        +--------------------+--------------+--------------+-------------+-------------+
        | r4  2 adults       |              | afghanistan  | afghanistan | afghanistan |
        |                    |              | afghanistan  | afghanistan | afghanistan |
        +====================+==============+==============+=============+=============+
        | arr  Afghanistan   |              | 3            |             |             |
        | arrivals  Italy    | 1            | 2            |             |             |
        | arrivals  Russia   | 1            |              |             |             |
        +====================+==============+==============+=============+=============+
        | pernoc Afghanistan |              | 3            | 3           |             |
        | pernoctations Italy| 1            | 2            |             |             |
        | pernoc Russia      | 1            |              |             |             |
        +====================+==============+==============+=============+=============+
        | depar Afghanistan  |              |              |             | 3           |
        | departures Italy   |              | 1            | 2           |             |
        | departures Russia  |              | 1            |             |             |
        +====================+==============+==============+=============+=============+
        """
        # ARRANGE
        self.ideal_scenario()
        start_date = datetime.date(2021, 2, 1)
        second_date = datetime.date(2021, 2, 2)
        third_date = datetime.date(2021, 2, 3)
        end_date = datetime.date(2021, 2, 4)

        expected_result = {
            self.country_italy.code: {
                start_date: {
                    "arrivals": 1,
                    "pernoctations": 1,
                },
                second_date: {
                    "arrivals": 2,
                    "pernoctations": 2,
                    "departures": 1,
                },
                third_date: {
                    "departures": 2,
                },
            },
            self.country_russia.code: {
                start_date: {
                    "arrivals": 1,
                    "pernoctations": 1,
                },
                second_date: {
                    "departures": 1,
                },
            },
            self.country_afghanistan.code: {
                second_date: {
                    "arrivals": 3,
                    "pernoctations": 3,
                },
                third_date: {
                    "pernoctations": 3,
                },
                end_date: {
                    "departures": 3,
                },
            },
        }
        # ACT
        nationalities = self.env["pms.ine.wizard"].ine_countries(
            start_date, end_date, self.pms_property1.id
        )
        # ASSERT
        self.assertDictEqual(nationalities, expected_result)

    def test_spain_arrivals_departures_pernoctations_by_date(self):
        """
        +==========================+============+============+=========+========+
        |                          |     01     |     02     |   03    |   04   |
        +==========================+============+============+=========+========+
        | r1  2 adults             | Ourense    | Ourense    |         |        |
        |                          | Pontevedra | Pontevedra |         |        |
        +--------------------------+------------+------------+---------+--------+
        | r2  2 adults             |            | Ourense    | Ourense |        |
        |                          |            | Ourense    | Ourense |        |
        +--------------------------+------------+------------+---------+--------+
        | r3  1 adult              |            | Madrid     | Madrid  | Madrid |
        +--------------------------+------------+------------+---------+--------+
        | r4  2 adults             |            | Madrid     | Madrid  | Madrid |
        |                          |            | Madrid     | Madrid  | Madrid |
        +==========================+============+============+=========+========+
        | arrivals  Madrid         |            | 3          |         |        |
        | arrivals  Ourense        | 1          | 2          |         |        |
        | arrivals  Pontevedra     | 1          |            |         |        |
        +==========================+============+============+=========+========+
        | pernoctations Madrid     |            | 3          | 3       |        |
        | pernoctations Ourense    | 1          | 2          |         |        |
        | pernoctations Pontevedra | 1          |            |         |        |
        0+=========================+============+============+=========+========+
        | departures Madrid        |            |            |         | 3      |
        | departures Ourense       |            | 1          | 2       |        |
        | departures Pontevedra    |            | 1          |         |        |
        +==========================+============+============+=========+========+
        """
        # ARRANGE
        self.ideal_scenario()
        start_date = datetime.date(2021, 2, 1)
        second_date = datetime.date(2021, 2, 2)
        third_date = datetime.date(2021, 2, 3)
        end_date = datetime.date(2021, 2, 4)

        country_spain = self.env["res.country"].search([("code", "=", "ES")])
        state_madrid = self.env["res.country.state"].search([("name", "=", "Madrid")])
        state_ourense = self.env["res.country.state"].search(
            [("name", "=", "Ourense (Orense)")]
        )
        state_pontevedra = self.env["res.country.state"].search(
            [("name", "=", "Pontevedra")]
        )

        self.checkin1.country_id = country_spain
        self.partner_1.country_id = country_spain
        self.checkin1.state_id = state_ourense
        self.partner_1.state_id = state_ourense

        self.checkin2.country_id = country_spain
        self.partner_2.country_id = country_spain
        self.checkin2.state_id = state_pontevedra
        self.partner_2.state_id = state_pontevedra

        self.checkin3.country_id = country_spain
        self.partner_3.country_id = country_spain
        self.checkin3.state_id = state_ourense
        self.partner_3.state_id = state_ourense

        self.checkin4.country_id = country_spain
        self.partner_4.country_id = country_spain
        self.checkin4.state_id = state_ourense
        self.partner_4.state_id = state_ourense

        self.checkin5.country_id = country_spain
        self.partner_5.country_id = country_spain
        self.checkin5.state_id = state_madrid
        self.partner_5.state_id = state_madrid

        self.checkin6.country_id = country_spain
        self.partner_6.country_id = country_spain
        self.checkin6.state_id = state_madrid
        self.partner_6.state_id = state_madrid

        self.checkin7.country_id = country_spain
        self.partner_7.country_id = country_spain
        self.checkin7.state_id = state_madrid
        self.partner_7.state_id = state_madrid

        expected_result = {
            country_spain.code: {
                state_madrid.ine_code: {
                    second_date: {
                        "arrivals": 3,
                        "pernoctations": 3,
                    },
                    third_date: {
                        "pernoctations": 3,
                    },
                    end_date: {
                        "departures": 3,
                    },
                },
                state_ourense.ine_code: {
                    start_date: {
                        "arrivals": 1,
                        "pernoctations": 1,
                    },
                    second_date: {
                        "arrivals": 2,
                        "pernoctations": 2,
                        "departures": 1,
                    },
                    third_date: {
                        "departures": 2,
                    },
                },
                state_pontevedra.ine_code: {
                    start_date: {
                        "arrivals": 1,
                        "pernoctations": 1,
                    },
                    second_date: {
                        "departures": 1,
                    },
                },
            }
        }
        # ACT
        nationalities = self.env["pms.ine.wizard"].ine_countries(
            start_date, end_date, self.pms_property1.id
        )
        # ASSERT
        self.assertDictEqual(nationalities, expected_result)

    def test_calculate_monthly_adr(self):
        """
        +-------------+-------+-------+-------+
        |             |  01   |  02   |  03   |
        +-------------+-------+-------+-------+
        | r1          | 25.00 |       |       |
        | r2          |       | 21.00 |       |
        | r3          |       | 25.00 | 25.00 |
        | r4          |       | 21.50 | 21.50 |
        +-------------+-------+-------+-------+
        | adr         | 25.00 | 22.50 | 23.25 |
        +-------------+-------+-------+-------+
        | monthly adr |        23.58          |
        +-------------+-------+-------+-------+
        """
        # ARRANGE
        self.ideal_scenario()
        start_date = datetime.date(2021, 2, 1)
        end_date = datetime.date(2021, 2, 28)
        expected_monthly_adr = 23.58

        # ACT
        wizard = self.env["pms.ine.wizard"].new(
            {
                "pms_property_id": self.pms_property1.id,
                "start_date": start_date,
                "end_date": end_date,
            }
        )

        monthly_adr = wizard.ine_calculate_adr(start_date, end_date)
        # ASSERT
        self.assertEqual(
            expected_monthly_adr,
            monthly_adr,
        )

    def test_calculate_monthly_revpar(self):
        """
        +----------------+-------+-------+-------+
        |                |  01   |  02   |  03   |
        +----------------+-------+-------+-------+
        | r1             | 25.00 |       |       |
        | r2             |       | 21.00 |       |
        | r3             |       | 25.00 | 25.00 |
        | r4             |       | 21.50 | 21.50 |
        +----------------+-------+-------+-------+
        | monthly revpar |        23.58          |
        +----------------+-------+-------+-------+
        num rooms avail = 5
        income = 25.00 + 21.00 + 25.00 + 25.00 + 21.50 + 21.50 = 139
        monthly revpar = 139 / (5 * 28) = 0.99
        """
        # ARRANGE
        self.ideal_scenario()
        start_date = datetime.date(2021, 2, 1)
        end_date = datetime.date(2021, 2, 28)
        expected_monthly_revpar = 0.99

        # ACT
        wizard = self.env["pms.ine.wizard"].new(
            {
                "pms_property_id": self.pms_property1.id,
                "start_date": start_date,
                "end_date": end_date,
            }
        )
        monthly_revpar = wizard.ine_calculate_revpar(start_date, end_date)
        # ASSERT
        self.assertEqual(
            expected_monthly_revpar,
            monthly_revpar,
        )

    def test_arrivals_departures_pernoctations_by_date_pending_checkins(self):
        """
        if unknown checkin =>  Madrid
        +==========================+============+============+=========+========+
        |                          |     01     |     02     |   03    |   04   |
        +==========================+============+============+=========+========+
        | r1  2 adults             | Russia     | Russia     |         |        |
        |                          | unknown    | unknown    |         |        |
        +--------------------------+------------+------------+---------+--------+
        | r2  2 adults             |            | unknown    | unknown |        |
        |                          |            | unknown    | unknown |        |
        +--------------------------+------------+------------+---------+--------+
        | r3  2 adults             |            | Russia     | Russia  | Russia |
        |                          |            | Russia     | Russia  | Russia |
        +==========================+============+============+=========+========+
        | arrivals  Russia         | 2          | 2          |         |        |
        | arrivals  Madrid         |            | 2          |         |        |
        +==========================+============+============+=========+========+
        | pernoctations Russia     | 2          | 2          | 2       |        |
        | pernoctations Madrid     |            | 2          |         |        |
        0+=========================+============+============+=========+========+
        | departures Russia        |            | 2          |         | 2      |
        | departures Madrid        |            |            | 2       |        |
        +==========================+============+============+=========+========+
        """
        # ARRANGE
        self.pending_checkins_scenario()
        start_date = datetime.date(2021, 2, 1)
        second_date = datetime.date(2021, 2, 2)
        third_date = datetime.date(2021, 2, 3)
        end_date = datetime.date(2021, 2, 4)

        expected_result = {
            self.country_russia.code: {
                start_date: {
                    "arrivals": 1,
                    "pernoctations": 1,
                },
                second_date: {
                    "arrivals": 2,
                    "pernoctations": 2,
                    "departures": 1,
                },
                third_date: {
                    "pernoctations": 2,
                },
                end_date: {
                    "departures": 2,
                },
            },
        }
        # ACT
        nationalities = self.env["pms.ine.wizard"].ine_countries(
            start_date, end_date, self.pms_property1.id
        )
        # ASSERT
        self.assertDictEqual(nationalities, expected_result)

    def test_arrivals_departures_pernoctations_by_date_no_nationality_raises_error(
        self,
    ):
        """
        +====================+==============+==============+=============+=============+
        |                    |      01      |      02      |     03      |   04        |
        +====================+==============+==============+=============+=============+
        | r1  2 adults       | italy, False | italy, False |             |             |
        +--------------------+--------------+--------------+-------------+-------------+
        | r2  2 adults       |              | italy,italy  | italy,italy |             |
        +--------------------+--------------+--------------+-------------+-------------+
        | r3  1 adult        |              | afghanistan  | afghanistan | afghanistan |
        +--------------------+--------------+--------------+-------------+-------------+
        | r4  2 adults       |              | afghanistan  | afghanistan | afghanistan |
        |                    |              | afghanistan  | afghanistan | afghanistan |
        +====================+==============+==============+=============+=============+
        | a  Afghanistan     |              | 3            |             |             |
        | arrivals  Italy    | 1            | 2            |             |             |
        | arrivals  Russia   | 1            |              |             |             |
        +====================+==============+==============+=============+=============+
        | perno Afghanistan  |              | 3            | 3           |             |
        | pernoctations Italy| 1            | 2            |             |             |
        | pernoc Russia      | 1            |              |             |             |
        +====================+==============+==============+=============+=============+
        | depart Afghanistan |              |              |             | 3           |
        | departures Italy   |              | 1            | 2           |             |
        | departures Russia  |              | 1            |             |             |
        +====================+==============+==============+=============+=============+
        """
        # ARRANGE
        self.ideal_scenario()
        self.reservation_1.checkin_partner_ids[1].country_id = False
        start_date = datetime.date(2021, 2, 1)
        end_date = datetime.date(2021, 2, 4)

        # ACT & ASSERT
        with self.assertRaises(
            ValidationError,
            msg="Cannot generate INE if some checkin partner has no nationality",
        ):
            self.env["pms.ine.wizard"].ine_countries(
                start_date, end_date, self.pms_property1.id
            )

    def test_spain_arrivals_departures_pernoctations_by_date_no_state_raises_error(
        self,
    ):
        """
        +==========================+============+============+=========+========+
        |                          |     01     |     02     |   03    |   04   |
        +==========================+============+============+=========+========+
        | r1  2 adults             | Ourense    | Ourense    |         |        |
        |                          | False      | False      |         |        |
        +--------------------------+------------+------------+---------+--------+
        | r2  2 adults             |            | Ourense    | Ourense |        |
        |                          |            | Ourense    | Ourense |        |
        +--------------------------+------------+------------+---------+--------+
        | r3  1 adult              |            | Madrid     | Madrid  | Madrid |
        +--------------------------+------------+------------+---------+--------+
        | r4  2 adults             |            | Madrid     | Madrid  | Madrid |
        |                          |            | Madrid     | Madrid  | Madrid |
        +==========================+============+============+=========+========+
        | arrivals  Madrid         |            | 3          |         |        |
        | arrivals  Ourense        | 1          | 2          |         |        |
        | arrivals  Pontevedra     | 1          |            |         |        |
        +==========================+============+============+=========+========+
        | pernoctations Madrid     |            | 3          | 3       |        |
        | pernoctations Ourense    | 1          | 2          |         |        |
        | pernoctations Pontevedra | 1          |            |         |        |
        0+=========================+============+============+=========+========+
        | departures Madrid        |            |            |         | 3      |
        | departures Ourense       |            | 1          | 2       |        |
        | departures Pontevedra    |            | 1          |         |        |
        +==========================+============+============+=========+========+
        """
        # ARRANGE
        self.ideal_scenario()
        start_date = datetime.date(2021, 2, 1)
        end_date = datetime.date(2021, 2, 4)

        country_spain = self.env["res.country"].search([("code", "=", "ES")])
        state_madrid = self.env["res.country.state"].search([("name", "=", "Madrid")])
        state_ourense = self.env["res.country.state"].search(
            [("name", "=", "Ourense (Orense)")]
        )

        self.checkin1.country_id = country_spain
        self.partner_1.country_id = country_spain
        self.checkin1.state_id = state_ourense
        self.partner_1.state_id = state_ourense

        self.checkin2.country_id = country_spain
        self.partner_2.country_id = country_spain
        self.checkin2.state_id = False
        self.partner_2.state_id = False

        self.checkin3.country_id = country_spain
        self.partner_3.country_id = country_spain
        self.checkin3.state_id = state_ourense
        self.partner_3.state_id = state_ourense

        self.checkin4.country_id = country_spain
        self.partner_4.country_id = country_spain
        self.checkin4.state_id = state_ourense
        self.partner_4.state_id = state_ourense

        self.checkin5.country_id = country_spain
        self.partner_5.country_id = country_spain
        self.checkin5.state_id = state_madrid
        self.partner_5.state_id = state_madrid

        self.checkin6.country_id = country_spain
        self.partner_6.country_id = country_spain
        self.checkin6.state_id = state_madrid
        self.partner_6.state_id = state_madrid

        self.checkin7.country_id = country_spain
        self.partner_7.country_id = country_spain
        self.checkin7.state_id = state_madrid
        self.partner_7.state_id = state_madrid

        # ACT & ASSERT
        with self.assertRaises(
            ValidationError,
            msg="Cannot generate INE if some checkin partner "
            "from Spain has no nationality",
        ):
            self.env["pms.ine.wizard"].ine_countries(
                start_date, end_date, self.pms_property1.id
            )

    def test_ine_xml_customer_and_channel_groups(self):
        """
        +=============================+=======+=======+=======+
        |                             |  01   |  02   |  03   |
        +=============================+=======+=======+=======+
        | r1 person, offline          | 25.00 |       |       |
        | r2 person, online           |       | 21.00 |       |
        | r3 person, offline          |       | 25.00 | 25.00 |
        | r4 company, offline         |       | 21.50 | 21.50 |
        +=============================+=======+=======+=======+
        persons = 4 nights, companies = 2, internet = 1, others = 5
        -> 50 + 25 + 12.5 + 62.5 = 150 -> 33.33 / 16.67 / 8.33 / 41.67 %
        """
        # ARRANGE
        self.ideal_scenario()
        self._configure_ine_property()
        sale_channel_online = self.env["pms.sale.channel"].create(
            {
                "name": "Web",
                "channel_type": "direct",
                "is_on_line": True,
            }
        )
        self.reservation_2.sale_channel_origin_id = sale_channel_online
        self.reservation_4.partner_id = self.env["res.partner"].create(
            {
                "name": "Company test",
                "is_company": True,
            }
        )
        wizard = self.env["pms.ine.wizard"].create(
            {
                "pms_property_id": self.pms_property1.id,
                "start_date": datetime.date(2021, 2, 1),
                "end_date": datetime.date(2021, 2, 28),
            }
        )

        # ACT
        wizard.ine_generate_xml()
        prices = ET.fromstring(base64.b64decode(wizard.txt_binary)).find("PRECIOS")

        # ASSERT
        expected = {
            "PCTN_HABITACIONES_OCUPADAS_PARTICULARES": "33.33",
            "ADR_PARTICULARES": "24.33",
            "PCTN_HABITACIONES_OCUPADAS_EMPRESAS": "16.67",
            "ADR_EMPRESAS": "21.50",
            "PCTN_HABITACIONES_OCUPADAS_INTERNET": "8.33",
            "ADR_INTERNET": "21.00",
            "PCTN_HABITACIONES_OCUPADAS_OTROS": "41.67",
            "ADR_OTROS": "23.83",
        }
        self.assertDictEqual(
            {tag: prices.find(tag).text for tag in expected},
            expected,
        )

    def _configure_ine_property(self, survey_type="hotel"):
        self.company1.vat = "ESA12345674"
        self.pms_property1.write(
            {
                "street": "Fake Street 123",
                "zip": "28001",
                "city": "Madrid",
                "phone": "+34600000000",
                "website": "https://www.example.com",
                "ine_tourism_number": "REG-12345",
                "ine_permanent_staff": 2,
            }
        )
        self.pms_property1.partner_id.state_id = self.env.ref("base.state_es_m")
        if survey_type == "apartments":
            self.pms_property1.ine_category_id = self.env.ref(
                "pms_l10n_es.turism_category_57"
            )
            self.pms_property1.write(
                {
                    "ine_informant_name": "Informant Name",
                    "ine_informant_job": "Reception",
                    "ine_informant_email": "informant@example.com",
                }
            )
        else:
            self.pms_property1.ine_category_id = self.env.ref(
                "pms_l10n_es.turism_category_1"
            )

    def _generate_ine_document(self):
        wizard = self.env["pms.ine.wizard"].new(
            {
                "pms_property_id": self.pms_property1.id,
                "start_date": datetime.date(2021, 2, 1),
                "end_date": datetime.date(2021, 2, 28),
            }
        )
        wizard.ine_generate_xml()
        return etree.fromstring(base64.b64decode(wizard.txt_binary))

    def _assert_valid_against_schema(self, document, fixture_name):
        xsd_path = get_module_resource("pms_l10n_es", "tests/fixtures", fixture_name)
        schema = etree.XMLSchema(etree.parse(xsd_path))
        self.assertTrue(
            schema.validate(document),
            "\n".join(str(error) for error in schema.error_log),
        )

    def test_generate_xml_hotel_validates_published_schema(self):
        """By default the hotel survey follows the schema published by the
        INE, which declares no namespace."""
        # ARRANGE
        self.ideal_scenario()
        self._configure_ine_property()
        # ACT
        document = self._generate_ine_document()
        # ASSERT
        self.assertEqual(document.tag, "ENCUESTA")
        self._assert_valid_against_schema(document, "ine_hotel_survey_published.xsd")

    def test_generate_xml_hotel_qualified_namespace(self):
        """When the questionnaire requires the namespace-qualified variant,
        the namespace is taken from the config parameter."""
        # ARRANGE
        self.ideal_scenario()
        self._configure_ine_property()
        namespace = "https://iria.ine.es/schemas/ec7dbd57-d3ab-473a-a3e5-d32d8c1e17a0"
        self.env["ir.config_parameter"].sudo().set_param(
            "pms_l10n_es.ine_xml_namespace_hotel", namespace
        )
        # ACT
        document = self._generate_ine_document()
        # ASSERT
        self.assertEqual(document.tag, "{%s}ENCUESTA" % namespace)
        self._assert_valid_against_schema(document, "iria_hotel_survey.xsd")

    def test_generate_xml_hotel_percents_sum_exactly_100(self):
        """Printed occupancy percentages must add up to exactly 100.00."""
        # ARRANGE
        self.ideal_scenario()
        self._configure_ine_property()
        # ACT
        document = self._generate_ine_document()
        # ASSERT
        prices_tag = document.find("PRECIOS")
        total = sum(
            Decimal(element.text) for element in prices_tag if "PCTN_" in element.tag
        )
        self.assertEqual(total, Decimal("100.00"))

    def test_generate_xml_hotel_decimals_have_two_digits(self):
        """All decimal values must be printed with exactly 2 decimals."""
        # ARRANGE
        self.ideal_scenario()
        self._configure_ine_property()
        # ACT
        document = self._generate_ine_document()
        # ASSERT
        prices_tag = document.find("PRECIOS")
        for element in prices_tag:
            self.assertRegex(element.text, r"^\d+\.\d{2}$")

    def test_generate_xml_apartments_validates_published_schema(self):
        """By default the apartments survey follows the schema published by
        the INE, which declares no namespace."""
        # ARRANGE
        self.ideal_scenario()
        self._configure_ine_property(survey_type="apartments")
        # ACT
        document = self._generate_ine_document()
        # ASSERT
        self.assertEqual(document.tag, "APARTAMENTOS")
        self._assert_valid_against_schema(
            document, "ine_apartments_survey_published.xsd"
        )

    def test_generate_xml_apartments_qualified_namespace(self):
        """The namespace-qualified variant of the apartments survey, which is
        the one accepted so far on upload, honors the questionnaire schema."""
        # ARRANGE
        self.ideal_scenario()
        self._configure_ine_property(survey_type="apartments")
        namespace = "https://iria.ine.es/schemas/15b6131c-259d-42ff-96a1-3fe0800dfdd1"
        self.env["ir.config_parameter"].sudo().set_param(
            "pms_l10n_es.ine_xml_namespace_apartments", namespace
        )
        # ACT
        document = self._generate_ine_document()
        # ASSERT
        self.assertEqual(document.tag, "{%s}APARTAMENTOS" % namespace)
        self._assert_valid_against_schema(document, "iria_apartments_survey.xsd")

    def test_apartments_capacity_typologies(self):
        """Rooms are grouped by typology, inferring it from capacity when
        it is not set explicitly."""
        # ARRANGE
        self.room_double_1.ine_apartment_type = "apt_4_6"
        rooms = self.env["pms.room"].search(
            [
                ("pms_property_id", "=", self.pms_property1.id),
                ("in_ine", "=", True),
            ]
        )
        # ACT
        capacity = self.env["pms.ine.wizard"].ine_apartments_capacity(
            self.pms_property1
        )
        # ASSERT
        self.assertEqual(capacity["apt_4_6"]["units"], 1)
        self.assertEqual(
            sum(capacity[apartment_type]["units"] for apartment_type in capacity),
            len(rooms),
        )
        self.assertEqual(
            sum(capacity[apartment_type]["seats"] for apartment_type in capacity),
            sum(rooms.mapped("capacity")),
        )

    def test_apartments_rates_split_weekend_nights(self):
        """Friday and Saturday nights go to the weekend rate, the rest to the
        normal one, and both shares add up to exactly 100."""
        # ARRANGE
        empty = dict.fromkeys(INE_APARTMENT_TYPES, 0)

        def day(units):
            return {"occupied": dict(empty, apt_2_4=units), "extra_beds": 0}

        occupancy = {
            datetime.date(2021, 2, 3): day(1),  # Wednesday
            datetime.date(2021, 2, 4): day(1),  # Thursday
            datetime.date(2021, 2, 5): day(2),  # Friday
            datetime.date(2021, 2, 6): day(1),  # Saturday
            datetime.date(2021, 2, 7): day(1),  # Sunday
            datetime.date(2021, 2, 8): day(0),  # Monday, empty
        }
        wizard = self.env["pms.ine.wizard"].new(
            {
                "pms_property_id": self.pms_property1.id,
                "start_date": datetime.date(2021, 2, 1),
                "end_date": datetime.date(2021, 2, 28),
            }
        )
        property_model = type(self.env["pms.property"])

        # ACT
        with patch.object(property_model, "_get_adr", return_value=60.0):
            rates = wizard._ine_apartments_rates(
                self.pms_property1, occupancy, [], "apt_2_4"
            )
            other = wizard._ine_apartments_rates(
                self.pms_property1, occupancy, [], "studio"
            )

        # ASSERT
        self.assertEqual(rates["weekend"]["percent"], 50.0)
        self.assertEqual(rates["normal"]["percent"], 50.0)
        self.assertEqual(rates["weekend"]["adr"], 60.0)
        self.assertEqual(rates["normal"]["adr"], 60.0)
        self.assertEqual(
            other,
            {
                "normal": {"adr": 0.0, "percent": 0.0},
                "weekend": {"adr": 0.0, "percent": 0.0},
            },
        )

    def test_apartments_missing_informant_raises(self):
        """The apartments survey requires the informant contact data."""
        # ARRANGE
        self.ideal_scenario()
        self._configure_ine_property(survey_type="apartments")
        self.pms_property1.ine_informant_email = False
        # ACT & ASSERT
        with self.assertRaises(
            ValidationError,
            msg="Cannot generate the apartments survey without informant",
        ):
            self._generate_ine_document()

    def test_generate_xml_expands_partial_month(self):
        """A period shorter than the month is expanded to the whole month."""
        # ARRANGE
        self.ideal_scenario()
        self._configure_ine_property()
        wizard = self.env["pms.ine.wizard"].new(
            {
                "pms_property_id": self.pms_property1.id,
                "start_date": datetime.date(2021, 2, 8),
                "end_date": datetime.date(2021, 2, 14),
            }
        )
        # ACT
        wizard.ine_generate_xml()
        # ASSERT
        self.assertEqual(wizard.start_date, datetime.date(2021, 2, 1))
        self.assertEqual(wizard.end_date, datetime.date(2021, 2, 28))

    def test_generate_xml_range_crossing_months(self):
        """A range reaching into the next month reports the first one only.

        Keeping both months repeats day numbers inside a place of residence
        and the survey schema rejects the file, because the day is a key
        there.
        """
        # ARRANGE
        self.ideal_scenario()
        self._configure_ine_property()
        namespace = "https://iria.ine.es/schemas/ec7dbd57-d3ab-473a-a3e5-d32d8c1e17a0"
        self.env["ir.config_parameter"].sudo().set_param(
            "pms_l10n_es.ine_xml_namespace_hotel", namespace
        )
        wizard = self.env["pms.ine.wizard"].new(
            {
                "pms_property_id": self.pms_property1.id,
                "start_date": datetime.date(2021, 2, 1),
                "end_date": datetime.date(2021, 3, 1),
            }
        )
        # ACT
        wizard.ine_generate_xml()
        document = etree.fromstring(base64.b64decode(wizard.txt_binary))
        # ASSERT
        self.assertEqual(wizard.end_date, datetime.date(2021, 2, 28))
        for residency_tag in document.iter("{%s}RESIDENCIA" % namespace):
            days = [
                movement_tag.findtext("{%s}N_DIA" % namespace)
                for movement_tag in residency_tag
                if movement_tag.tag.endswith("MOVIMIENTO")
            ]
            self.assertEqual(len(days), len(set(days)), "Repeated day in a residence")
        self._assert_valid_against_schema(document, "iria_hotel_survey.xsd")

    def test_configuration_problems_list_every_missing_field(self):
        """The property reports all the missing data at once, not the first."""
        # ARRANGE
        self._configure_ine_property()
        self.pms_property1.write(
            {
                "ine_tourism_number": False,
                "city": False,
                "phone": "123",
            }
        )
        # ACT
        problems = self.pms_property1.ine_configuration_problems()
        # ASSERT
        self.assertFalse(self.pms_property1.ine_ready)
        self.assertEqual(len(problems), 3, "\n".join(problems))
        self.assertEqual(self.pms_property1.ine_blocking_reasons, "\n".join(problems))

    def test_configuration_problems_seats_below_room_capacity(self):
        """Declaring fewer seats than the rooms offer breaks the survey."""
        # ARRANGE
        self._configure_ine_property()
        self.pms_property1.ine_seats = 0
        # ACT
        problems = self.pms_property1.ine_configuration_problems()
        # ASSERT
        self.assertFalse(self.pms_property1.ine_ready)
        self.assertTrue(
            any("seats" in problem for problem in problems), "\n".join(problems)
        )

    def test_configuration_problems_empty_when_ready(self):
        """A fully configured property reports nothing to fix."""
        # ARRANGE
        self._configure_ine_property()
        # ACT & ASSERT
        self.assertEqual(self.pms_property1.ine_configuration_problems(), [])
        self.assertTrue(self.pms_property1.ine_ready)

    def test_check_xml_content_detects_broken_daily_chain(self):
        """Guests cannot vanish: the INE checks the daily chain per residence."""
        # ARRANGE
        self._configure_ine_property()
        wizard = self.env["pms.ine.wizard"].new(
            {
                "pms_property_id": self.pms_property1.id,
                "start_date": datetime.date(2021, 2, 1),
                "end_date": datetime.date(2021, 2, 28),
            }
        )
        survey_tag = ET.Element("ENCUESTA")
        header_tag = ET.SubElement(survey_tag, "CABECERA")
        ET.SubElement(header_tag, "DIAS_ABIERTO_MES_REFERENCIA").text = "28"
        accommodation_tag = ET.SubElement(survey_tag, "ALOJAMIENTO")
        residency_tag = ET.SubElement(accommodation_tag, "RESIDENCIA")
        ET.SubElement(residency_tag, "ID_PROVINCIA_ISLA").text = "ES300"
        for day, (arrivals, departures, stays) in {
            1: (2, 0, 2),
            2: (0, 0, 0),  # two guests disappear without checking out
        }.items():
            movement_tag = ET.SubElement(residency_tag, "MOVIMIENTO")
            ET.SubElement(movement_tag, "N_DIA").text = "%02d" % day
            ET.SubElement(movement_tag, "ENTRADAS").text = str(arrivals)
            ET.SubElement(movement_tag, "SALIDAS").text = str(departures)
            ET.SubElement(movement_tag, "PERNOCTACIONES").text = str(stays)
        # ACT & ASSERT
        with self.assertRaises(
            ValidationError, msg="A broken daily chain must be reported"
        ):
            wizard._ine_check_xml_content(survey_tag)

    def test_content_rules_run_without_a_record(self):
        """The rules only need the built file, so they read on their own."""
        # ARRANGE
        survey_tag = ET.Element("ENCUESTA")
        header_tag = ET.SubElement(survey_tag, "CABECERA")
        ET.SubElement(header_tag, "DIAS_ABIERTO_MES_REFERENCIA").text = "28"
        accommodation_tag = ET.SubElement(survey_tag, "ALOJAMIENTO")
        residency_tag = ET.SubElement(accommodation_tag, "RESIDENCIA")
        ET.SubElement(residency_tag, "ID_PROVINCIA_ISLA").text = "ES300"
        for day, (arrivals, departures, stays) in {
            1: (2, 0, 2),
            2: (0, 0, 0),  # two guests disappear without checking out
        }.items():
            movement_tag = ET.SubElement(residency_tag, "MOVIMIENTO")
            ET.SubElement(movement_tag, "N_DIA").text = "%02d" % day
            ET.SubElement(movement_tag, "ENTRADAS").text = str(arrivals)
            ET.SubElement(movement_tag, "SALIDAS").text = str(departures)
            ET.SubElement(movement_tag, "PERNOCTACIONES").text = str(stays)
        # ACT
        problems = check_survey_content(survey_tag, 28)
        # ASSERT: the message has to name the day, which is what the
        # establishment needs to find the guest behind it
        self.assertEqual(len(problems), 1)
        self.assertIn("ES300", problems[0])
        self.assertIn("2", problems[0])

    def test_phone_keeps_the_thirteen_characters_of_the_schema(self):
        """The survey schemas take up to 13 characters in TELEFONO_1."""
        # ARRANGE
        self.ideal_scenario()
        self._configure_ine_property()
        self.pms_property1.phone = "+34 971 30 41 24 9"
        # ACT
        document = self._generate_ine_document()
        # ASSERT
        self.assertEqual(document.findtext("CABECERA/TELEFONO_1"), "+349713041249")

    def test_extra_beds_from_guests_over_room_capacity(self):
        """A guest beyond the places of the room sleeps in an extra bed.

        Most establishments never sell an extra bed as a service, so the
        only trace of a cot is the guest registered in a room that does not
        have a fixed bed for them.
        """
        # ARRANGE
        self.ideal_scenario()
        self._configure_ine_property()
        reservation = self.env["pms.reservation"].create(
            {
                "checkin": datetime.date(2021, 2, 10),
                "checkout": datetime.date(2021, 2, 11),
                "preferred_room_id": self.room_double_3.id,
                "partner_id": self.partner_1.id,
                "adults": 2,
                # a child that does not take a place of the room: the
                # commercial reading of a cot, and what the establishments
                # of the fleet record for a baby
                "children": 1,
                "pms_property_id": self.pms_property1.id,
                "sale_channel_origin_id": self.sale_channel_direct1.id,
            }
        )
        for partner in (self.partner_1, self.partner_2, self.partner_3):
            checkin = self.env["pms.checkin.partner"].create(
                {
                    "partner_id": partner.id,
                    "reservation_id": reservation.id,
                    "street": "Test street 1",
                    "city": "Test city",
                    "zip": "08001",
                }
            )
            with freeze_time("2021-02-10"):
                checkin.action_on_board()
        # ACT
        extra_beds = self.env["pms.ine.wizard"]._ine_get_extra_beds(
            self.pms_property1, datetime.date(2021, 2, 10)
        )
        # ASSERT: three guests in a room offering two places
        self.assertEqual(extra_beds, 1)

    def test_extra_beds_keep_the_sold_services(self):
        """Selling the extra bed is still a valid way of reporting it."""
        # ARRANGE: reservation 4 carries an extra bed service
        self.ideal_scenario()
        # ACT
        extra_beds = self.env["pms.ine.wizard"]._ine_get_extra_beds(
            self.pms_property1, datetime.date(2021, 2, 2)
        )
        # ASSERT
        self.assertEqual(extra_beds, 1)

    def test_generate_xml_reports_the_extra_beds(self):
        """The file carries the extra beds and stays within the seats.

        Overnight stays over the declared seats are rejected by the INE
        (XML_12), and that is what happens when the guest is counted but
        the bed they sleep in is not.
        """
        # ARRANGE
        self.ideal_scenario()
        self._configure_ine_property()
        self.pms_property1.ine_seats = 10
        reservation = self.env["pms.reservation"].create(
            {
                "checkin": datetime.date(2021, 2, 10),
                "checkout": datetime.date(2021, 2, 11),
                "preferred_room_id": self.room_double_3.id,
                "partner_id": self.partner_1.id,
                "adults": 2,
                # a child that does not take a place of the room: the
                # commercial reading of a cot, and what the establishments
                # of the fleet record for a baby
                "children": 1,
                "pms_property_id": self.pms_property1.id,
                "sale_channel_origin_id": self.sale_channel_direct1.id,
            }
        )
        for partner in (self.partner_1, self.partner_2, self.partner_3):
            checkin = self.env["pms.checkin.partner"].create(
                {
                    "partner_id": partner.id,
                    "reservation_id": reservation.id,
                    "street": "Test street 1",
                    "city": "Test city",
                    "zip": "08001",
                }
            )
            with freeze_time("2021-02-10"):
                checkin.action_on_board()
        # ACT
        document = self._generate_ine_document()
        # ASSERT
        movement_tag = document.find(
            "HABITACIONES/HABITACIONES_MOVIMIENTO[HABITACIONES_N_DIA='10']"
        )
        self.assertEqual(movement_tag.findtext("PLAZAS_SUPLETORIAS"), "1")
        self._assert_valid_against_schema(document, "ine_hotel_survey_published.xsd")

    def test_country_code_falls_back_to_the_alpha_3(self):
        """Every country the INE lists is reached through its alpha-3."""
        # ACT & ASSERT
        self.assertEqual(
            self.env["pms.ine.wizard"]._ine_get_country_code(self.country_italy),
            "ITA",
        )

    def test_country_code_of_the_ine_wins_over_the_alpha_3(self):
        """Kosovo has no alpha-3 in ISO, and the INE codes it as KOS."""
        # ARRANGE
        kosovo = self.env.ref("base.xk")
        # ACT & ASSERT
        self.assertFalse(kosovo.code_alpha3)
        self.assertEqual(
            self.env["pms.ine.wizard"]._ine_get_country_code(kosovo), "KOS"
        )

    def test_country_without_code_is_reported(self):
        """A country with no code would empty ID_PAIS and fail the schema."""
        # ARRANGE
        country = self.env["res.country"].create(
            {"name": "Country without codes", "code": "ZZ"}
        )
        # ACT & ASSERT
        with self.assertRaises(
            ValidationError, msg="A country with no INE code must be reported"
        ):
            self.env["pms.ine.wizard"]._ine_get_country_code(country)

    def test_generate_xml_requires_guest_movements(self):
        """A period without guest movements cannot produce a valid file."""
        # ARRANGE
        self._configure_ine_property()
        wizard = self.env["pms.ine.wizard"].new(
            {
                "pms_property_id": self.pms_property1.id,
                "start_date": datetime.date(2021, 2, 1),
                "end_date": datetime.date(2021, 2, 28),
            }
        )
        # ACT & ASSERT
        with self.assertRaises(
            ValidationError,
            msg="Cannot generate the INE file without guest movements",
        ):
            wizard.ine_generate_xml()

    def test_generate_xml_short_phone_raises(self):
        """The survey schema requires at least 9 digits in the phone."""
        # ARRANGE
        self.ideal_scenario()
        self._configure_ine_property()
        self.pms_property1.phone = "12345"
        # ACT & ASSERT
        with self.assertRaises(
            ValidationError, msg="Cannot generate the INE file with a short phone"
        ):
            self._generate_ine_document()

    def test_generate_xml_hotel_rate_and_percentage_are_consistent(self):
        """Every client type with a rate reports a non-zero percentage and
        vice versa, as the INE content validations require."""
        # ARRANGE
        self.ideal_scenario()
        self._configure_ine_property()
        # ACT
        document = self._generate_ine_document()
        # ASSERT
        prices_tag = document.find("PRECIOS")
        # the INE does not name both tags of a client type symmetrically
        client_types = [
            ("ADR_TOUROPERADOR_TRADICIONAL", "TOUROPERADOR_TRADICIONAL"),
            ("ADR_TOUROPERADOR_ONLINE", "TOUROPERADOR_ONLINE"),
            ("ADR_EMPRESAS", "EMPRESAS"),
            ("ADR_AGENCIA_DE_VIAJE_TRADICIONAL", "AGENCIA_TRADICIONAL"),
            ("ADR_AGENCIA_DE_VIAJE_ONLINE", "AGENCIA_ONLINE"),
            ("ADR_PARTICULARES", "PARTICULARES"),
            ("ADR_GRUPOS", "GRUPOS"),
            ("ADR_INTERNET", "INTERNET"),
            ("ADR_OTROS", "OTROS"),
        ]
        for adr_tag, percent_key in client_types:
            rate = Decimal(prices_tag.find(adr_tag).text)
            percent = Decimal(
                prices_tag.find("PCTN_HABITACIONES_OCUPADAS_" + percent_key).text
            )
            self.assertEqual(
                rate > 0,
                percent > 0,
                f"{adr_tag}: rate {rate} and percentage {percent} are inconsistent",
            )

    def test_order_number_is_kept_in_the_property(self):
        """The order number is fixed per establishment: it is prefilled from
        the property and kept there when filled in the wizard."""
        # ARRANGE
        self.ideal_scenario()
        self._configure_ine_property()
        wizard = self.env["pms.ine.wizard"].new(
            {
                "pms_property_id": self.pms_property1.id,
                "start_date": datetime.date(2021, 2, 1),
                "end_date": datetime.date(2021, 2, 28),
            }
        )
        self.assertFalse(wizard.ine_order_number)
        # ACT
        wizard.ine_order_number = "2026HOT0361"
        wizard.ine_generate_xml()
        # ASSERT
        self.assertEqual(self.pms_property1.ine_order_number, "2026HOT0361")
        prefilled = self.env["pms.ine.wizard"].new(
            {
                "pms_property_id": self.pms_property1.id,
                "start_date": datetime.date(2021, 2, 1),
                "end_date": datetime.date(2021, 2, 28),
            }
        )
        self.assertEqual(prefilled.ine_order_number, "2026HOT0361")
