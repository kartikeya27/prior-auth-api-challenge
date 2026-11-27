# AWS Deployment Guide

## Deployment status

The application is containerized and independently
tested through GitHub Actions.

AWS infrastructure has not been provisioned.

The original engineering challenge requires AWS
compatibility rather than a live cloud deployment.

This guide describes a proposed synthetic-data
deployment.

## Architecture

- Amazon ECR: application container registry.
- Amazon ECS Fargate: application runtime.
- Amazon RDS PostgreSQL 16: persistent database.
- Application Load Balancer: HTTPS ingress.
- AWS Certificate Manager: TLS certificates.
- AWS Secrets Manager: database and JWT credentials.
- Amazon CloudWatch: logging and monitoring.
- Amazon VPC: network isolation.

## Step 1: Build and publish the image

Prerequisites:

- AWS CLI configured with authorized credentials.
- Docker with the required target architecture.
- An existing private ECR repository.
- Successful GitHub Actions verification.

Build the image for the ECS ARM64 runtime:

    docker build --platform linux/arm64 \
        -t prior-auth-api:local .

For an x86_64 ECS task, build linux/amd64 instead.

Before publishing the cloud image, include the
official RDS CA certificate bundle in a derived
image or provide it through a controlled,
read-only deployment mechanism.

The examples below assume an ECS task with
access to /etc/rds/global-bundle.pem.

Authenticate to ECR using AWS CLI:

    aws ecr get-login-password --region "$AWS_REGION" \
      | docker login --username AWS \
        --password-stdin "$ECR_REGISTRY"

Set ECR_REGISTRY to the registry hostname and
AWS_REGION to the selected AWS region.

Tag and publish the final cloud-ready image:

    IMAGE_TAG=$(git rev-parse --short HEAD)

    docker tag prior-auth-api:aws \
        "$ECR_REGISTRY/prior-auth-api:$IMAGE_TAG"

    docker push \
        "$ECR_REGISTRY/prior-auth-api:$IMAGE_TAG"

The prior-auth-api:aws image must first be built
with the RDS trust bundle available at the
documented path. The current local Dockerfile
does not include that bundle.

Use immutable release tags and record image digests.

## Step 2: Configure networking

Create a VPC spanning at least two availability zones.

Place the ECS service in private subnets.

Place RDS in private database subnets.

Configure security groups:

- ALB: HTTPS from authorized client networks.
- ECS: TCP 8015 from the ALB security group.
- RDS: TCP 5432 from approved ECS and migration
  security groups.

Do not expose PostgreSQL publicly.

Provide NAT connectivity or appropriate VPC
endpoints for ECR, Secrets Manager, CloudWatch
and other required AWS services.

## Step 3: Provision PostgreSQL

Configure an RDS PostgreSQL 16 instance.

Enable:

- Encryption at rest.
- Enforced TLS connections.
- Automated backups.
- Point-in-time recovery.
- Appropriate monitoring and maintenance policies.

Use Multi-AZ deployment when required by the
availability and recovery objectives.

Provision separate migration and runtime users.

Follow database-security.md for role configuration.

## Step 4: Configure secrets

Store separate DATABASE_URL values for:

- Application runtime.
- Migration tasks.

Store the synthetic identity signing key separately.

The runtime connection string has the form:

    postgresql+psycopg://prior_auth_app:PASSWORD@RDS_ENDPOINT:5432/prior_auth?sslmode=verify-full&sslrootcert=/etc/rds/global-bundle.pem

URL-encode credential components where required.

PASSWORD and RDS_ENDPOINT are placeholders.

Do not commit real connection strings.

Inject DATABASE_URL and JWT_SECRET through
the ECS task definition secrets configuration.

Use separate execution roles or scoped permissions
so that the application cannot retrieve the
migration database credential.

Use the official RDS certificate bundle and verify
server identity with sslmode=verify-full.

Do not disable certificate validation.

Restart application tasks after secret rotation
when secrets are injected as environment variables.

## Step 5: Apply database migrations

Run the migration image as a separate ECS task
using the migration credentials.

Override its container command with:

    python -m alembic upgrade head

Verify the migration task exits successfully.

Apply deploy/postgres/runtime_grants.sql through
an authorized PostgreSQL administration session.

For synthetic demonstration environments only,
run a separate seed task:

    python -m scripts.seed_data

Never run the synthetic seed script against
a real healthcare database.

## Step 6: Configure the ECS task

Initial demonstration settings:

| Setting | Value |
|---|---|
| Launch type | Fargate |
| Network mode | awsvpc |
| Operating system | Linux |
| CPU architecture | ARM64 or matching image |
| CPU | 512 units |
| Memory | 1024 MiB |
| Container port | 8015 |
| Runtime user | 10001:10001 |
| Root filesystem | Read-only |
| Linux capabilities | Drop ALL |
| Logging | awslogs |

These CPU and memory values are starting points,
not measured production capacity requirements.

Configure the task execution role for ECR,
CloudWatch and the required Secrets Manager
resources.

Do not attach unnecessary AWS permissions
to the application task role.

Configure the task health check:

    CMD-SHELL
    python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8015/health/live', timeout=3).close()"

Create an ECS service using the task definition.

Use an IP target group for Fargate.

Configure the load balancer health check:

    /health/ready

Require HTTP 200 for a healthy target.

The readiness endpoint also checks the
expected database migration revision.

## Step 7: Verify deployment

Using an authorized client:

- Verify HTTPS and certificate validity.
- Verify liveness and readiness.
- Verify unauthorized access returns HTTP 401.
- Verify synthetic identity authentication.
- Submit a synthetic authorization.
- Claim and finalize the authorization.
- Verify member-facing response redaction.
- Verify administrative audit history.
- Confirm restricted database permissions.
- Confirm correlation IDs in CloudWatch.

Do not expose a demo identity system as a
production healthcare service.

Restrict access to the synthetic deployment.

## Step 8: Monitoring

Configure operational alarms for:

- Unhealthy load balancer targets.
- API HTTP 5xx responses.
- Elevated response latency.
- ECS CPU and memory pressure.
- RDS connection saturation.
- RDS storage capacity.
- Failed deployment and migration tasks.

Use X-Request-ID to correlate support incidents.

Restrict access to operational logs and define
retention policies.

## Step 9: Release and recovery

Build and test each release before publishing.

Apply migrations before starting the corresponding
application version.

Use the ECS deployment circuit breaker where
appropriate.

For application-only failures, redeploy a known
compatible image.

For database changes, verify compatibility before
rolling back the application.

Do not automatically downgrade production schemas.

Test database restoration independently.

## Production gaps

- No live AWS deployment has been performed.
- Infrastructure is not provisioned using IaC.
- Production identity provider integration is absent.
- The cloud-specific TLS trust bundle is not yet
  packaged in the current Docker image.
- Load testing and disaster recovery remain unverified.
- Centralized secrets rotation is not implemented.
- HIPAA compliance has not been established.

Only synthetic data is permitted in this project.

## AWS references

- https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task_definition_parameters.html
- https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task_execution_IAM_role.html
- https://docs.aws.amazon.com/AmazonECS/latest/developerguide/secrets-envvar-secrets-manager.html
- https://docs.aws.amazon.com/AmazonECS/latest/developerguide/fargate-task-networking.html
- https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/PostgreSQL.Concepts.General.SSL.html

## Building the AWS-specific container

The repository includes deploy/aws/Dockerfile.

Build the base image with the target architecture.

Use a temporary build directory containing only
the AWS Dockerfile and public RDS CA bundle.

    TLS_CONTEXT=$(mktemp -d)

    cp deploy/aws/Dockerfile "$TLS_CONTEXT/Dockerfile"

    curl --fail --silent --show-error --location \
      https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem \
      --output "$TLS_CONTEXT/global-bundle.pem"

    docker build --platform linux/arm64 \
      -t prior-auth-api:aws "$TLS_CONTEXT"

    rm -rf "$TLS_CONTEXT"

Use a local Docker builder that can access the
previously built prior-auth-api:local image.

Verify certificate availability and runtime user:

    docker run --rm --entrypoint python \
      prior-auth-api:aws \
      -c "import os; from pathlib import Path; assert os.getuid() == 10001; assert Path('/etc/rds/global-bundle.pem').stat().st_size > 0; print('PASS')"

The cloud image build and RDS TLS connectivity
must be verified before deployment.

## Building the AWS-specific container

The repository includes deploy/aws/Dockerfile.

Build the base image with the target architecture.

Use a temporary build directory containing only
the AWS Dockerfile and public RDS CA bundle.

    TLS_CONTEXT=$(mktemp -d)

    cp deploy/aws/Dockerfile "$TLS_CONTEXT/Dockerfile"

    curl --fail --silent --show-error --location \
      https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem \
      --output "$TLS_CONTEXT/global-bundle.pem"

    docker build --platform linux/arm64 \
      -t prior-auth-api:aws "$TLS_CONTEXT"

    rm -rf "$TLS_CONTEXT"

Use a local Docker builder that can access the
previously built prior-auth-api:local image.

Verify certificate availability and runtime user:

    docker run --rm --entrypoint python \
      prior-auth-api:aws \
      -c "import os; from pathlib import Path; assert os.getuid() == 10001; assert Path('/etc/rds/global-bundle.pem').stat().st_size > 0; print('PASS')"

The cloud image build and RDS TLS connectivity
must be verified before deployment.
