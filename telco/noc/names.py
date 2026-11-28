"""Invented place names, people and change wording."""

REGIONS = (
    ("BRK", "Brackenridge"),
    ("HLM", "Holmwood"),
    ("KBY", "Kestrel Bay"),
    ("LRD", "Larkdown"),
    ("MRV", "Marrowvale"),
    ("TLW", "Thornlow"),
)
PROTECTED = frozenset({0, 1, 4, 5})  # regions whose aggregation router has a protection link
SITE_FIRST = ("Ash", "Birch", "Cinder", "Dunmore", "Elder", "Fennel", "Gorse", "Hollin")
SITE_SECOND = ("Hill", "Cross", "Mill", "Ridge", "Quarry", "Farm", "Wharf", "Green")
OWNERS = ("a.varga", "m.hale", "j.okafor", "r.lindqvist", "s.moreau", "t.nakamura", "p.duarte")
CHANGE_SUMMARIES = (
    "Firmware patch on {t}",
    "NTP server list update on {t}",
    "SNMP trap target change on {t}",
    "Logging level adjustment on {t}",
    "Interface description clean-up on {t}",
    "QoS marking review on {t}",
    "Access list tidy-up on {t}",
    "Capacity licence audit on {t}",
)
WINDOW_TEXTS = (
    "Battery bank replacement",
    "Antenna alignment survey",
    "Optical shelf cleaning",
    "Software baseline upgrade",
    "Cabinet air filter service",
)
