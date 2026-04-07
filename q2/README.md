# Q2 — EC2 Deployment

## Instance Details

| Field | Value |
|---|---|
| **Public IP** | `3.16.112.159` |
| **IAM Role ARN** | `arn:aws:iam::008087132728:role/arxiv-ec2-role` |
| **Deployment method** | Docker |

---

## Deployment Steps Taken

### Part A — EC2 Instance

Launched a `t3.micro` Ubuntu Server 24.04 LTS instance with:
- Auto-assigned public IP in the default VPC / public subnet
- Security group inbound rules: port 22 (SSH) and port 8080 (Flask API)

### Part B — IAM Role

Created an IAM policy (`arxiv-papers-read`) with the following permissions:

```json
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Action": [
                "dynamodb:Query",
                "dynamodb:GetItem",
                "dynamodb:BatchGetItem",
                "dynamodb:Scan",
                "dynamodb:DescribeTable"
            ],
            "Resource": "arn:aws:dynamodb:*:*:table/arxiv-papers*"
        }
    ]
}
```

Created an IAM role (`arxiv-ec2-role`) with trusted entity type **AWS service → EC2** and attached the policy above. Attached the role to the running instance via **Actions → Security → Modify IAM role**.

Verified on the instance with:
```bash
aws sts get-caller-identity
```

### Part C — Docker Deployment

Copied the q1 application to the instance:
```bash
scp -i <key-file> -r q1/ ubuntu@<public-ip>:~/arxiv-api
```

SSH'd in and built/ran the container:
```bash
ssh -i <key-file> ubuntu@<public-ip>
cd arxiv-api
docker build -t arxiv-api:latest .
docker run -d -p 8080:8080 arxiv-api:latest
```

The `-d` flag runs the container in the background. The EC2 instance metadata service automatically provides AWS credentials to boto3 via the attached IAM role — no `AWS_ACCESS_KEY_ID` environment variables needed.

---

## Verification

```bash
# Health check
curl http://<public-ip>:8080/api/stats

# Login and capture token
TOKEN=$(curl -s -X POST http://<public-ip>:8080/api/login \
    -H "Content-Type: application/json" \
    -d '{"username": "admin", "password": "secret"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['token'])")

# Query papers
curl -H "Authorization: Bearer $TOKEN" \
    "http://<public-ip>:8080/api/papers?category=cs.LG&limit=5"
```

---

## Issues Encountered

- Port 8080 could not be added during instance launch; added it after launch via EC2 → Security Groups → Edit inbound rules.
- `.pem` key file was located in Downloads folder and moved to project directory before use.
