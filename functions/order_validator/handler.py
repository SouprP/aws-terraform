import json
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)

VALID_STATUSES = {"pending", "confirmed", "shipped", "cancelled"}


def lambda_handler(event, context):
    order = event.get("order", event)
    errors = []

    if order.get("quantity", 0) < 1:
        errors.append("quantity must be >= 1")

    if order.get("unit_price", 0) <= 0:
        errors.append("unit_price must be positive")

    if order.get("status") not in VALID_STATUSES:
        errors.append(f'invalid status: {order.get("status")}')

    return {
        "order": order,
        "valid": len(errors) == 0,
        "errors": errors,
    }