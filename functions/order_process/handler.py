import json, logging, boto3, os

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3 = boto3.client('s3')
BUCKET = os.environ['ORDER_BUCKET']

sns = boto3.client('sns')
TOPIC_ARN = os.environ['NOTIFY_TOPIC_ARN']


def process_order(order: dict) -> dict:
    total = order['quantity'] * order['unit_price']
    priority = 'high' if total > 1000 else 'normal'
    return {**order, 'total': total, 'priority': priority, 'processed': True}


def lambda_handler(event, context):
    # Called from Step Functions — event is the order directly
    if 'Records' not in event:
        order = event.get('order', event)
        result = process_order(order)
        key = f"processed/{order['order_id']}.json"
        s3.put_object(
            Bucket=BUCKET,
            Key=key,
            Body=json.dumps(result),
            ContentType='application/json'
        )

        logger.info(f'Saved processed order to {key}')

        sns.publish(
            TopicArn=TOPIC_ARN,
            Subject=f'Order {order["order_id"]} processed',
            Message=(
                f'Order {order["order_id"]} has been processed.\n'
                f'Customer: {order["customer"]}\n'
                f'Total: {result["total"]:.2f} PLN\n'
                f'Priority: {result["priority"]}'
            )
        )

        return result

    # Called from SQS trigger — event has a Records list
    for record in event['Records']:
        order = json.loads(record['body'])
        logger.info(f'Processing order {order["order_id"]}')
        result = process_order(order)
        key = f"processed/{order['order_id']}.json"
        s3.put_object(
            Bucket=BUCKET,
            Key=key,
            Body=json.dumps(result),
            ContentType='application/json'
        )
        logger.info(f'Saved processed order to {key}')