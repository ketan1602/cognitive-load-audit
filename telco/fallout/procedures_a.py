"""Operator procedures, part 1. Each: (description, body, resource file name, resource text)."""

NOTE = "Optionally record the fix with add_note on the order itself.\n"
ESCALATE = "If a check below does not hold, this procedure does not apply: do not improvise.\n"

PROCEDURES_A = {
    "address_mismatch": (
        "Use when an order fails VALIDATE with E2210 and its service address differs from the "
        "inventory address record it points to.",
        "# Address mismatch\n\n" + ESCALATE + "\n"
        "1. get_order: note `address_ref` and `service_address`.\n"
        "2. get_inventory_record on `address_ref`. The inventory address is authoritative.\n"
        "3. Only if the two addresses differ: update_order_field with field `service_address` "
        "and the inventory address copied exactly.\n"
        "4. retry_activation with from_step `validate`.\n\n"
        + NOTE
        + "See references/address-rules.md.\n",
        "address-rules.md",
        "Inventory addresses are canonical for the network. CRM customer data and old notes may "
        "use other formats or abbreviations; never copy those. Records with status `superseded` "
        "are history, ignore them.\n",
    ),
    "feature_code_mismatch": (
        "Use when an order fails VALIDATE with E2210, the address is fine, and an order feature "
        "code is not included in the customer's plan.",
        "# Feature code mismatch\n\n" + ESCALATE + "\n"
        "1. get_order: read `feature_codes` and `account`.\n"
        "2. get_billing_account: read `plan_features`.\n"
        "3. For each order code not in `plan_features`, take the plan code with the same base "
        "feature (the middle segment, see references/feature-bases.md). Keep the codes that "
        "were already valid.\n"
        "4. update_order_field with field `feature_codes` and the full corrected "
        "comma-separated list.\n"
        "5. retry_activation with from_step `validate`.\n\n" + NOTE,
        "feature-bases.md",
        "A feature code is FC-<BASE>-<VARIANT>, for example FC-ROUTER-PLUS has base ROUTER. "
        "Plans differ only in the variant. Never change the product or the plan to fit the "
        "codes.\n",
    ),
    "number_reservation_conflict": (
        "Use when an order fails RESOURCE_ALLOCATE with E4091 because its number is reserved by "
        "another order that has been cancelled.",
        "# Number reservation conflict\n\n" + ESCALATE + "\n"
        "1. get_order: note `number_id`.\n"
        "2. get_inventory_record on the number: `holder` is another order.\n"
        "3. get_order on that holder. Only if its state is `cancelled` the reservation is stale.\n"
        "4. release_number on the order's number.\n"
        "5. retry_activation with from_step `resource_allocate`.\n\n"
        "Never release a number held by a live order.\n" + NOTE,
        "",
        "",
    ),
    "port_unavailable": (
        "Use when an order fails RESOURCE_ALLOCATE with E4091 because its assigned port is "
        "faulty or already bound to another order (the number is fine).",
        "# Port unavailable\n\n" + ESCALATE + "\n"
        "1. get_order: note `port_id` and `address_ref`; check the number is not held by "
        "another order.\n"
        "2. get_inventory_record on the port: faulty, or bound to another order.\n"
        "3. get_inventory_record on `address_ref`: read `serving_device`.\n"
        "4. search_inventory kind `port`, query the serving device, status `free`. "
        "See references/port-selection.md.\n"
        "5. reassign_port with the chosen free port.\n"
        "6. retry_activation with from_step `resource_allocate`.\n\n" + NOTE,
        "port-selection.md",
        "The replacement port must be on the address's serving device. Free ports on other "
        "devices are in the wrong area and make activation fail with E4092.\n",
    ),
}
