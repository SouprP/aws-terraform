import json
import logging
import boto3, os
from datetime import datetime, timezone

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3 = boto3.client('s3')
BUCKET = os.environ['ORDER_BUCKET']

sqs = boto3.client('sqs')
QUEUE_URL = os.environ['ORDER_QUEUE_URL']

REQUIRED_FIELDS = [
    "order_id",
    "customer",
    "product",
    "quantity",
    "unit_price",
    "status",
]

VALID_STATUSES = {"pending", "confirmed", "shipped", "cancelled"}


def validate_order(order: dict) -> list[str]:
    """Return a list of validation error messages, or empty list if valid."""
    errors = []

    for field in REQUIRED_FIELDS:
        if field not in order:
            errors.append(f"Missing required field: {field}")

    if "status" in order and order["status"] not in VALID_STATUSES:
        errors.append(f"Invalid status: {order['status']}")

    if "quantity" in order:
        if not isinstance(order["quantity"], int) or order["quantity"] < 1:
            errors.append("quantity must be a positive integer")

    if "unit_price" in order:
        if not isinstance(order["unit_price"], (int, float)) or order["unit_price"] <= 0:
            errors.append("unit_price must be a positive number")

    return errors


def lambda_handler(event, context):
    logger.info(f"Received event: {json.dumps(event)}")

    order = event.get("body")

    if isinstance(order, str):
        order = json.loads(order)
    else:
        order = event  # direct test invocation

    errors = validate_order(order)
    if len(errors) > 0:
        return {
            'statusCode': 400,
            'body': json.dumps({'errors': errors})
        }

    order_id = order.get("order_id", "UNKNOWN")
    status = order.get("status", "unknown")
    quantity = order.get("quantity", 0)
    unit_price = order.get("unit_price", 0.0)

    total = quantity * unit_price

    # Enrich order record
    record = {
        **order,
        "total": total,
        "received_at": datetime.now(timezone.utc).isoformat(),
    }

    # Write to S3
    key = f"orders/{record['order_id']}.json"

    s3.put_object(
        Bucket=BUCKET,
        Key=key,
        Body=json.dumps(record),
        ContentType="application/json",
    )

    sqs.send_message(
        QueueUrl=QUEUE_URL,
        MessageBody=json.dumps(record)
    )
    logger.info('Message sent to SQS')
    logger.info(f"Saved order to s3://{BUCKET}/{key}")

    return {
        "statusCode": 200,
        "body": json.dumps({
            "order_id": record["order_id"],
            "total": total,
            "s3_key": key,
        }),
    }