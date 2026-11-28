"""Existing difficulties must keep generating byte-identical data for a given seed."""

import hashlib

import pytest

from telco.noc import generate

PINNED = {
    ("easy", 0): "2513ed68801227cab2374634f8bf4f0eb677dec5798cebc45830509869434e61",
    ("easy", 7): "20121698b576c06282a6b6f7b3081f7fa0e306194a6ad763cac8c80eb4a1dac6",
    ("medium", 0): "f11b41a0f130ab77ceeadb89d675128ecb7d19e757a85eabc8d82e79b14b3516",
    ("medium", 7): "dc63e79dbce22287577bc2bdc327d5d39425898c6cd1cf75f3d88e72b665431b",
    ("hard", 0): "ecd028e14e7411d0e10d9ca4ccb9dedd303107c2eef07a6acd399f361ad5b6a4",
    ("hard", 7): "30ff3e65ae13f391ef3eb3d3062d677ffee5c487cd303a3adcb4117bece6c131",
}


@pytest.mark.parametrize("key", PINNED)
def test_render_all_hash_is_pinned(key):
    difficulty, seed = key
    text = generate(seed, difficulty).render_all()
    assert hashlib.sha256(text.encode()).hexdigest() == PINNED[key]
