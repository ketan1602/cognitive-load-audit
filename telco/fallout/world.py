"""The in-memory data of one scenario: CRM, inventory, billing, activation logs."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field


@dataclass
class World:
    orders: dict[str, dict] = field(default_factory=dict)
    customers: dict[str, dict] = field(default_factory=dict)
    inventory: dict[str, dict] = field(default_factory=dict)
    billing: dict[str, dict] = field(default_factory=dict)
    logs: dict[str, list[dict]] = field(default_factory=dict)

    def clone(self) -> World:
        return copy.deepcopy(self)

    def entity_ids(self) -> list[str]:
        return [*self.orders, *self.customers, *self.inventory, *self.billing]

    def entity(self, eid: str):
        if eid in self.orders:
            return (self.orders[eid], self.logs.get(eid, []))
        for table in (self.customers, self.inventory, self.billing):
            if eid in table:
                return table[eid]
        return None

    def citable_ids(self) -> set[str]:
        ids = set(self.entity_ids())
        for holder in (*self.orders.values(), *self.customers.values()):
            ids.update(n["id"] for n in holder["notes"])
        for entries in self.logs.values():
            ids.update(e["id"] for e in entries)
        return ids

    def customer_orders(self, customer_id: str) -> list[dict]:
        return [o for o in self.orders.values() if o["customer"] == customer_id]
