terraform {
    required_providers {
        aws = {
            source = "hashicorp/aws"
            version = "~> 6.0"
        }
    }

    backend "s3" {
      bucket = "tfstates-272518"
      key = "order-pipeline/terraform.tfstate"
      region = "us-east-1"
      # dynamodb_table = "terraform-locks"
      use_lockfile = true
      encrypt = true
    }
}

provider "aws" {
    region = "us-east-1"
    # shared_credentials_files = ["./credentials"]
    # profile = "default"
}

provider "archive" {}
data "aws_iam_role" "lab_role" {
    name = "LabRole"
}

# data "aws_caller_identity" "current" {}

# output "aws_account_id" {
#   value = data.aws_caller_identity.current.account_id
# }

##########################################################
# AWS Secrets Managment
# resource "aws_ssm_parameter" "api_key" {
  
# }


##########################################################
# S3 Bucket creation
resource "aws_s3_bucket" "orders-s3-bucket" {
    bucket = "orders-272518"
}

resource "aws_s3_bucket" "terraform-state-s3-bucket" {
    bucket = "tfstates-272518"
}

# SQS Queue
resource "aws_sqs_queue" "orders-sqs-queue" {
    name = "order-queue"
}

# SQS trigger for lambda
resource "aws_lambda_event_source_mapping" "sqs_to_processor" {
    event_source_arn = aws_sqs_queue.orders-sqs-queue.arn
    function_name = module.order_process.lambda_function_name
    batch_size = 1
}

resource "aws_sns_topic" "orders-sns-notifications" {
    name = "order-notifications"
}

resource "aws_sns_topic_subscription" "sns-target-email" {
    topic_arn = aws_sns_topic.orders-sns-notifications.arn
    protocol = "email"
    endpoint = "272518@student.pwr.edu.pl"
}


resource "aws_sfn_state_machine" "order_pipeline" {
  name     = "order-pipeline"
  role_arn = data.aws_iam_role.lab_role.arn
  type     = "STANDARD"

  definition = jsonencode({
    Comment = "Order validation and enrichment pipeline"
    StartAt = "ValidateOrder"
    States = {
      ValidateOrder = {
        Type     = "Task"
        Resource = module.order_validator.lambda_function_arn
        Next     = "CheckValidation"
      }
      CheckValidation = {
        Type = "Choice"
        Choices = [
          {
            Variable      = "$.valid"
            BooleanEquals = true
            Next          = "ProcessOrder"
          }
        ]
        Default = "OrderRejected"
      }
      ProcessOrder = {
        Type     = "Task"
        Resource = module.order_process.lambda_function_arn
        End      = true
      }
      OrderRejected = {
        Type  = "Fail"
        Error = "ValidationFailed"
        Cause = "Order did not pass validation"
      }
    }
  })
}

##########################################################
# Order Ingest Function
module "order_ingest" {
    source        = "./modules/lambda_function"
    function_name = "order-ingest"
    handler       = "handler.lambda_handler"
    runtime       = "python3.11"
    role_arn      = data.aws_iam_role.lab_role.arn
    source_dir    = "${path.module}/functions/order_ingest"
    
    environment_vars = {
        ORDER_BUCKET = aws_s3_bucket.orders-s3-bucket.id
        ORDER_QUEUE_URL = aws_sqs_queue.orders-sqs-queue.url
        STAGE = "dev"
    }
}

##########################################################
# Order Process Function
module "order_process" {
    source        = "./modules/lambda_function"
    function_name = "order-process"
    handler       = "handler.lambda_handler"
    runtime       = "python3.11"
    role_arn      = data.aws_iam_role.lab_role.arn
    source_dir    = "${path.module}/functions/order_process"

    environment_vars = {
        ORDER_BUCKET = aws_s3_bucket.orders-s3-bucket.id
        ORDER_QUEUE_URL = aws_sqs_queue.orders-sqs-queue.url
        NOTIFY_TOPIC_ARN = aws_sns_topic.orders-sns-notifications.arn
        STAGE = "dev"
    }
}

# Order Queue Function
module "order_validator" {
  source        = "./modules/lambda_function"
  function_name = "order-validator"
  handler       = "handler.lambda_handler"
  runtime       = "python3.11"
  role_arn      = data.aws_iam_role.lab_role.arn
  source_dir    = "${path.module}/functions/order_validator"
}