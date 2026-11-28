"""The synthetic regional network: radio sites -> aggregation router -> uplink -> core router ->
core functions, with power feeds serving site clusters."""

from __future__ import annotations

import random

from telco.noc.names import PROTECTED, REGIONS, SITE_FIRST, SITE_SECOND
from telco.noc.records import Element

CORE_FUNCTIONS = (
    ("CORE-UPF-01", "user plane function"),
    ("CORE-UPF-02", "user plane function"),
    ("CORE-AMF-01", "access and mobility function"),
    ("CORE-AMF-02", "access and mobility function"),
    ("CORE-DNS-01", "resolver"),
    ("CORE-HSS-01", "subscriber database"),
)


def _core(els: dict[str, Element]) -> None:
    for ident, label in CORE_FUNCTIONS:
        els[ident] = Element(ident, "core_nf", "CORE", label)
    for n in ("01", "02"):
        deps = (f"CORE-UPF-{n}", f"CORE-AMF-{n}")
        els[f"CR-{n}"] = Element(f"CR-{n}", "core_router", "CORE", "core router", deps)


def _region(rng: random.Random, els: dict[str, Element], index: int, code: str, sites: int):
    agg, link, cr = f"AGG-{code}-01", f"LNK-{code}-01", f"CR-0{index % 2 + 1}"
    protection = f"LNK-{code}-02" if index in PROTECTED else "none"
    els[agg] = Element(agg, "agg_router", code, "aggregation router", (link,))
    els[agg].attrs = {"protection": protection, "topology": "hub_and_spoke"}
    els[link] = Element(link, "link", code, "uplink", (cr,), (agg, cr), {"role": "primary"})
    if protection != "none":
        other = "CR-0" + str(2 - index % 2)
        attrs = {"role": "protection"}
        els[protection] = Element(
            protection, "link", code, "protection path", (other,), (agg, other)
        )
        els[protection].attrs = attrs
    for n in (1, 2):
        els[f"PWR-{code}-{n}"] = Element(f"PWR-{code}-{n}", "power_feed", code, "mains feed")
    for k in range(sites):
        ident = f"SITE-{code}-{k + 1:03d}"
        feed = f"PWR-{code}-{k % 2 + 1}"
        label = f"{rng.choice(SITE_FIRST)} {rng.choice(SITE_SECOND)}"
        els[ident] = Element(ident, "site", code, label, (agg, feed), attrs={"tech": "LTE+NR"})


def build_topology(rng: random.Random, sites_per_region: int) -> dict[str, Element]:
    els: dict[str, Element] = {}
    _core(els)
    for index, (code, _name) in enumerate(REGIONS):
        _region(rng, els, index, code, sites_per_region)
    return els
