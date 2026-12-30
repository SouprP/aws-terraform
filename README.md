# AWS Serverless Order Pipeline

Serverless order ingestion, validation, and processing pipeline on **AWS**, provisioned with modular **Terraform** (Infrastructure as Code) and deployed through an automated **GitHub Actions** CI/CD workflow.

## Architecture Overview

Incoming JSON orders are validated, stored in **Amazon S3**, and processed either asynchronously through an **Amazon SQS** queue or through an orchestrated **AWS Step Functions** state machine with **Amazon SNS** email notifications:

1. **Order Ingestion (`order-ingest` Lambda):**
   - Validates required fields (`order_id`, `customer`, `product`, `quantity`, `unit_price`, `status`).
   - Enriches the payload with calculated `total` and UTC `received_at` metadata.
   - Writes the raw order record to `s3://<orders-bucket>/orders/<order_id>.json` and publishes a message to the `order-queue` SQS queue.
2. **Order Validation (`order-validator` Lambda):**
   - Evaluates business rules (`quantity >= 1`, `unit_price > 0`, valid order status) and returns a structured validation result for Step Functions branching.
3. **Order Processing (`order-process` Lambda):**
   - Triggered either via **SQS event source mapping** or as a **Step Functions** task.
   - Calculates order total, assigns processing priority (`high` for orders above `1000`, otherwise `normal`), writes processed output to `s3://<orders-bucket>/processed/<order_id>.json`, and publishes an email summary to the `order-notifications` **SNS** topic.
4. **Step Functions Workflow (`order-pipeline`):**
   - `ValidateOrder` -> `CheckValidation` (`Choice` state on `$.valid`) -> `ProcessOrder` (on valid input) or `OrderRejected` (`Fail` state on invalid input).

```mermaid
flowchart LR
    Client["Order JSON"] --> Ingest["order-ingest (Lambda)"]
    Ingest -->|Raw JSON| S3[("Amazon S3")]
    Ingest --> SQS[["order-queue (SQS)"]]
    SQS --> Process["order-process (Lambda)"]

    SFN["Step Functions (order-pipeline)"] --> Validate["order-validator (Lambda)"]
    Validate -->|valid = true| Process
    Validate -->|valid = false| Fail["OrderRejected (Fail)"]
    Process -->|Processed JSON| S3
    Process --> SNS(("order-notifications (SNS)"))
```

## Tech Stack

- **Cloud Services:** AWS Lambda (Python 3.11), AWS Step Functions, Amazon S3, Amazon SQS, Amazon SNS, Amazon CloudWatch Logs
- **Infrastructure as Code:** Terraform (`hashicorp/aws ~> 6.0`, remote S3 backend with state locking and encryption, reusable `lambda_function` module)
- **Testing & Quality:** `pytest`, `moto` (mocked AWS services), `flake8`
- **CI/CD:** GitHub Actions

## Repository Structure

```text
aws-terraform/
├── .github/workflows/
│   └── terraform.yml               # CI/CD pipeline (flake8 -> pytest/moto -> Terraform plan & apply)
├── functions/
│   ├── order_ingest/handler.py     # Validates, enriches, stores in S3, and sends to SQS
│   ├── order_validator/handler.py  # Step Functions validation task
│   └── order_process/handler.py    # Processes orders from SQS or Step Functions and notifies SNS
├── modules/
│   └── lambda_function/            # Reusable Terraform module (zip packaging, Lambda, CloudWatch Logs)
├── tests/
│   └── test_handlers.py            # Unit tests with moto (@mock_aws) for S3, SQS, and SNS
└── main.tf                         # Root Terraform configuration (S3, SQS, SNS, Step Functions, Lambdas)
```

## Running Tests Locally

Unit tests mock all AWS calls locally with `moto`, so no AWS credentials are required:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install pytest moto boto3 flake8

# Run syntax / lint checks
flake8 ./functions ./tests --count --select=E9,F63,F7,F82 --show-source --statistics

# Run mocked AWS unit tests
pytest tests/
```

## Deploying with Terraform

1. Configure AWS credentials (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN` if using temporary session credentials) for `us-east-1`.
2. Update bucket names and notification target in `main.tf` if deploying to a new AWS account.
3. Initialize and apply:

```bash
terraform init
terraform plan
terraform apply
```

## Sample Order Payload

```json
{
  "order_id": "ORD-1001",
  "customer": "Jane Doe",
  "product": "Mechanical Keyboard",
  "quantity": 2,
  "unit_price": 450.00,
  "status": "pending"
}
```
