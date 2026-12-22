"""Input data contract.

A company supplies three tables. Only the first two are required.

    outlets       one row per shop in the outlet universe (covered or not)
    distributors  one row per distributor, with its warehouse location
    monthly       one row per distributor per month (optional; needed for the scorecard history)

Each column is described once here; the template, the validator and the docs
all read from this module.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Column:
    name: str
    kind: str            # "id", "text", "float", "int", "day", "class", "month"
    required: bool
    description: str
    example: str
    aliases: tuple = ()  # other headers accepted for this column


OUTLETS = [
    Column("outlet_id", "id", True, "Unique code of the shop, dealer or customer (census, DMS or ERP)", "LHR-000123",
           ("outlet_code", "shop_id", "customer_id", "customer_code", "dealer_id", "dealer_code", "retailer_id")),
    Column("lat", "float", True, "Latitude in decimal degrees", "31.5204", ("latitude",)),
    Column("lon", "float", True, "Longitude in decimal degrees", "74.3587", ("lng", "long", "longitude")),
    Column("area", "text", False, "Town, sector or market name used in reports", "Gulberg", ("town", "locality", "sector")),
    Column("outlet_type", "text", False, "Channel, e.g. Kiryana, Wholesale, Dealer, Sub-dealer", "Kiryana",
           ("channel", "type", "dealer_type", "customer_type")),
    Column("weekly_potential_rs", "float", False,
           "Estimated weekly purchase from your company if served (from sales history or a census estimate). "
           "Needed if outlet_class is blank.", "4500", ("potential", "weekly_potential")),
    Column("outlet_class", "class", False, "A, B or C. If blank, the planner sets it from potential (top 15% A, next 35% B)",
           "B", ("class", "category")),
    Column("distributor_id", "id", False, "Distributor or depot that serves it today. Blank means not covered",
           "D01", ("serving_distributor", "distributor", "depot", "depot_id")),
    Column("territory_distributor", "id", False,
           "Distributor whose territory the shop sits in, covered or not. If blank, the nearest serving pattern is used",
           "D01", ("territory",)),
    Column("booker_id", "id", False, "Field rep who visits it today (order booker, sales officer)", "D01-B03",
           ("booker", "dsr_id", "ob_id", "so_id", "sales_officer", "sales_rep", "rep_id", "tso_id")),
    Column("beat_day", "day", False, "Day it is visited today: 1-6 or Mon-Sat", "Tue", ("day", "visit_day", "pjp_day")),
]

DISTRIBUTORS = [
    Column("distributor_id", "id", True, "Distributor or depot code, as used in the outlets table", "D01",
           ("distributor_code", "code", "depot", "depot_id")),
    Column("name", "text", False, "Distributor name", "Ravi Traders", ("distributor_name",)),
    Column("wh_lat", "float", True, "Warehouse latitude", "31.5560", ("warehouse_lat", "lat", "latitude")),
    Column("wh_lon", "float", True, "Warehouse longitude", "74.3130", ("warehouse_lon", "lon", "lng", "longitude")),
    Column("bookers", "int", False, "Field reps working for it today. If blank, counted from outlets.booker_id",
           "11", ("order_bookers", "booker_count", "sales_officers", "reps")),
]

MONTHLY = [
    Column("distributor_id", "id", True, "Distributor code", "D01", ("distributor_code",)),
    Column("month", "month", True, "Month as YYYY-MM", "2026-11", ("period",)),
    Column("booked_cases", "float", True, "Cases, bags or units ordered by customers (secondary orders)", "10500", ("ordered_cases", "ordered_bags")),
    Column("delivered_cases", "float", True, "Cases, bags or units delivered to customers (secondary sales)", "9980", ("secondary_cases", "delivered_bags", "secondary_bags")),
    Column("primary_cases", "float", True, "Bought from the company (primary sales)", "10200", ("purchased_cases", "primary_bags")),
    Column("closing_stock_cases", "float", True, "Stock at month end", "4300", ("stock_cases", "closing_stock", "closing_stock_bags")),
    Column("opening_stock_cases", "float", False, "Stock at month start. If blank, last month's closing", "4100", ()),
    Column("secondary_value_rs", "float", False, "Value of deliveries. If blank, quantity x price per case or bag", "23952000", ()),
    Column("bookers", "int", False, "Order bookers that month. If blank, the distributors table", "11", ()),
    Column("vans", "int", False, "Delivery vans that month. If blank, estimated from cases", "6", ()),
]

TABLES = {"outlets": OUTLETS, "distributors": DISTRIBUTORS, "monthly": MONTHLY}
REQUIRED_TABLES = ("outlets", "distributors")

DAY_NAMES = {"mon": 1, "monday": 1, "tue": 2, "tues": 2, "tuesday": 2, "wed": 3, "wednesday": 3,
             "thu": 4, "thur": 4, "thurs": 4, "thursday": 4, "fri": 5, "friday": 5, "sat": 6, "saturday": 6}

# Pakistan's rough bounding box; points outside get a warning, not an error
PK_LAT = (23.5, 37.2)
PK_LON = (60.8, 77.9)
