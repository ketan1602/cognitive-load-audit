"""Factories for inventory records. Each returns a plain dict and registers nothing itself."""

from __future__ import annotations

import random

from telco.fallout.clock import day
from telco.fallout.ids import IdPool
from telco.fallout.vocab import STREETS, TOWNS


def make_address(rng: random.Random) -> str:
    """House number always has two distinct digits so a transposition always differs."""
    num = rng.choice([n for n in range(12, 99) if n % 11])
    unit = f"Flat {rng.randrange(1, 9)}{rng.choice('ABCD')}"
    post = f"{rng.choice('KLMNPR')}{rng.choice('XYZ')}{rng.randrange(1, 9)} {rng.randrange(1, 9)}AB"
    street = rng.choice(STREETS)
    kind = rng.choice(["Road", "Street", "Avenue"])
    return f"{unit}, {num} {street} {kind}, {rng.choice(TOWNS)} {post}"


def device_name(rng: random.Random) -> str:
    return f"OLT-{rng.choice(TOWNS)[:4].upper()}-{rng.randrange(1, 9):02d}"


def number(ids: IdPool, rng: random.Random, status="available", holder=None) -> dict:
    msisdn = f"+99 {rng.randrange(200, 999)} {rng.randrange(1000000, 9999999)}"
    return {
        "id": ids.new("INV-NUM", 5),
        "kind": "number",
        "msisdn": msisdn,
        "status": status,
        "holder": holder,
        "updated": day(-rng.randrange(1, 90)),
    }


def port(ids: IdPool, rng: random.Random, device: str, status="free", holder=None) -> dict:
    label = f"{rng.randrange(1, 5)}/{rng.randrange(1, 9)}/{rng.randrange(1, 17)}"
    return {
        "id": ids.new("INV-PRT", 5),
        "kind": "port",
        "device": device,
        "label": label,
        "status": status,
        "holder": holder,
        "updated": day(-rng.randrange(1, 90)),
    }


def serial(rng: random.Random) -> str:
    return f"SN{rng.randrange(10**9, 10**10)}"


def device(ids: IdPool, rng: random.Random, status="in_stock", holder=None, sn=None) -> dict:
    return {
        "id": ids.new("INV-DEV", 5),
        "kind": "device",
        "serial": sn or serial(rng),
        "model": f"HG-{rng.choice([210, 340, 560])}",
        "status": status,
        "holder": holder,
        "updated": day(-rng.randrange(1, 90)),
    }


def address(ids: IdPool, rng: random.Random, text: str, serving: str, status="active") -> dict:
    return {
        "id": ids.new("INV-ADR", 5),
        "kind": "address",
        "address": text,
        "serving_device": serving,
        "status": status,
        "updated": day(-rng.randrange(1, 90)),
    }
