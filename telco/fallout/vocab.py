"""Invented vocabulary: people, places, plans, error codes. No real operator or vendor names."""

from __future__ import annotations

FIRST = ("Amara", "Bram", "Celia", "Dario", "Elin", "Farid", "Greta", "Hugo", "Ines", "Jonas")
FIRST += ("Kavya", "Leif", "Mira", "Niall", "Opal", "Pavel", "Quinn", "Rosa", "Soren", "Talia")
LAST = ("Ashdown", "Brennan", "Castellan", "Dunmore", "Eskridge", "Fairley", "Garrow", "Holloway")
LAST += (
    "Ironside",
    "Jessop",
    "Kellaway",
    "Lindqvist",
    "Marchetti",
    "Norwood",
    "Okafor",
    "Radcliffe",
)
STREETS = ("Birchfield", "Harrowgate", "Kestrel", "Linden", "Marlow", "Nettlebed", "Orchard")
STREETS += ("Pembridge", "Quarry", "Rookery", "Saltmarsh", "Tanner", "Underhill", "Vesper")
TOWNS = ("Ashbourne", "Redmarsh", "Colbrook", "Thornwick", "Eastvale", "Marlfield", "Stonebridge")

PLANS = {
    "FBR-100": ("FC-ROUTER-STD", "FC-STATICIP-RES", "FC-VOICE-STD"),
    "FBR-300": ("FC-ROUTER-PLUS", "FC-STATICIP-RES", "FC-VOICE-PLUS", "FC-WIFI-MESH"),
    "FBR-1000": ("FC-ROUTER-PRO", "FC-STATICIP-BUS", "FC-VOICE-PLUS", "FC-WIFI-MESH"),
}

STEPS = ("CREDIT_CHECK", "VALIDATE", "RESOURCE_ALLOCATE", "ACTIVATE")

ERRORS = {
    "E2210": "order validation rejected",
    "E3301": "possible duplicate order",
    "E4091": "resource allocation conflict",
    "E4092": "port outside serving area",
    "E4404": "resource not found",
    "E5003": "downstream timeout",
    "E5101": "credit not approved",
    "E8120": "port-in request rejected by donor operator: account holder mismatch",
    "E9040": "customer verification hold",
}

HINTS = {
    "E2210": ("check credit class", "contact data may be stale"),
    "E3301": ("check address data", "retry may succeed"),
    "E4091": ("number or port", "retry later"),
    "E4404": ("port lookup failed", "check cabinet"),
    "E5003": ("check device inventory", "possible address issue"),
}

STALE_NOTES = (
    "Customer asked to move the install date by one week, done.",
    "Address confirmed by phone at order capture.",
    "Possible duplicate raised earlier, closed as not a duplicate.",
    "Engineer visit rescheduled twice; serial may have changed on site.",
    "Customer called about credit decision, told to wait for the system.",
    "Number reservation extended by order desk.",
    "Promised callback after activation.",
)
