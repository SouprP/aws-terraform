import os
import sys
import json
import pytest
import boto3
from moto import mock_aws

# Inject functions path into environment so pytest can locate modules
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../functions')))

@pytest.fixture
def aws_setup():
    """Sets up standard environment overrides for test stability."""
    os.environ["AWS_DEFAULT_REGION"] = "us-east-1"
    os.environ["AWS_ACCESS_KEY_ID"] = "testing"
    os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
    os.environ["AWS_SECURITY_TOKEN"] = "testing"
    os.environ["AWS_SESSION_TOKEN"] = "testing"

@mock_aws
def test_order_validator(aws_setup):
    from order_validator.handler import lambda_handler
    mock_event = {"quantity": 5, "unit_price": 10.0, "status": "pending"}
    response = lambda_handler(mock_event, None)
    
    assert response["valid"] is True
    assert len(response["errors"]) == 0

@mock_aws
def test_order_ingest(aws_setup):
    s3 = boto3.client("s3", region_name="us-east-1")
    sqs = boto3.client("sqs", region_name="us-east-1")
    
    # 1. Spin up virtual target environment assets
    bucket_name = "test-orders-bucket"
    s3.create_bucket(Bucket=bucket_name)
    queue_url = sqs.create_queue(QueueName="test-queue")["QueueUrl"]
    
    os.environ["ORDER_BUCKET"] = bucket_name
    os.environ["ORDER_QUEUE_URL"] = queue_url
    
    from order_ingest.handler import lambda_handler
    mock_event = {
        "order_id": "ORD123",
        "customer": "John Doe",
        "product": "Laptop",
        "quantity": 1,
        "unit_price": 1200.00,
        "status": "pending"
    }
    
    response = lambda_handler(mock_event, None)
    assert response["statusCode"] == 200
    
    # 2. Assert file materialized inside simulated S3 space
    objects = s3.list_objects_v2(Bucket=bucket_name)
    assert len(objects.get("Contents", [])) == 1

@mock_aws
def test_order_process(aws_setup):
    s3 = boto3.client("s3", region_name="us-east-1")
    sns = boto3.client("sns", region_name="us-east-1")
    
    bucket_name = "test-processed-bucket"
    s3.create_bucket(Bucket=bucket_name)
    topic_arn = sns.create_topic(Name="test-topic")["TopicArn"]
    
    os.environ["ORDER_BUCKET"] = bucket_name
    os.environ["NOTIFY_TOPIC_ARN"] = topic_arn
    
    from order_process.handler import lambda_handler
    mock_event = {
        "order_id": "ORD789",
        "customer": "Jane Doe",
        "quantity": 2,
        "unit_price": 50.0,
        "status": "confirmed"
    }
    
    response = lambda_handler(mock_event, None)
    assert response["processed"] is True
    assert response["total"] == 100.0