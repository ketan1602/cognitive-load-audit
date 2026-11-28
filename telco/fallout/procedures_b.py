"""Operator procedures, part 2."""

from telco.fallout.procedures_a import ESCALATE, NOTE

PROCEDURES_B = {
    "device_serial_missing": (
        "Use when an order fails RESOURCE_ALLOCATE with E4404 because the device serial on the "
        "order does not exist in inventory.",
        "# Device serial missing\n\n" + ESCALATE + "\n"
        "1. get_order: note `device_serial`; search_inventory kind `device` with the serial "
        "finds nothing held by this order.\n"
        "2. search_inventory kind `device`, query the order id: the device shipped to this "
        "order.\n"
        "3. update_order_field with field `device_serial` and that serial copied exactly.\n"
        "4. retry_activation with from_step `resource_allocate`.\n\n"
        "Never use a serial held by another order, even if it looks almost identical.\n" + NOTE,
        "",
        "",
    ),
    "credit_check_timeout": (
        "Use when an order fails CREDIT_CHECK with E5003 and the billing account credit status "
        "is PENDING.",
        "# Credit check timeout\n\n" + ESCALATE + "\n"
        "1. get_activation_log: the failing step is CREDIT_CHECK.\n"
        "2. get_billing_account: `credit_status` is PENDING.\n"
        "3. retry_activation with from_step `credit_check`.\n\n" + NOTE,
        "",
        "",
    ),
    "duplicate_order": (
        "Use when an order fails VALIDATE with E3301 and the customer already has an earlier "
        "live order for the same product at the same service point.",
        "# Duplicate order\n\n" + ESCALATE + "\n"
        "1. list_customer_orders: find another order with the same product and `address_ref`, "
        "state in_progress or completed, created earlier than this one. A different product "
        "or site is not a duplicate.\n"
        "2. update_order_field on THIS order with field `duplicate_of` and the earlier order id. "
        "This closes the new order as a duplicate.\n\n"
        "Never touch the earlier order. Do not cancel it.\n" + NOTE,
        "",
        "",
    ),
    "stale_provisioning_timeout": (
        "Use when an order fails ACTIVATE with E5003 while the billing credit status is "
        "APPROVED: provisioning went stale.",
        "# Stale provisioning timeout\n\n" + ESCALATE + "\n"
        "1. get_activation_log: the failing step is ACTIVATE. Older resolved failures do not "
        "matter.\n"
        "2. get_billing_account: `credit_status` is APPROVED.\n"
        "3. retry_activation with from_step `activate`.\n\n" + NOTE,
        "",
        "",
    ),
}
