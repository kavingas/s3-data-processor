# S3 Data Processor

A containerized Python application that reads JSON files from S3, makes HTTP API calls based on the data, and writes results back to S3. Designed for deployment on Kubernetes clusters.

## Features

- **Batch Processing**: Processes all JSON files in an S3 path automatically
- **Base64 Encoding**: Payloads and response bodies are base64 encoded to prevent JSON encoding issues with special characters
- **Comprehensive Error Handling**: Captures all errors (validation, connection, timeout, API errors) with detailed information
- **Retry Logic**: Automatic retry with exponential backoff for network errors and 5xx responses
- **Complete Results**: Every request gets a result entry, whether successful or failed
- **Kubernetes Ready**: Includes deployment manifests with ConfigMap and Secret management
- **Secure**: Runs as non-root user, credentials mounted as secrets

## Architecture

```
S3 Bucket (requests/) → Application → External APIs
                           ↓
                    S3 Bucket (responses/)
```

The application:
1. Lists all `.json` files in `s3://bucket/requests/`
2. For each file, reads the JSON array of API requests
3. Executes each request with retry logic
4. Writes results to `s3://bucket/responses/same-filename.json`

## Docker Registry

### Build and Push Multi-Platform Image

Build and push a multi-platform Docker image to the registry:

```bash
docker buildx build \
--platform linux/amd64,linux/arm64 \
--push \
-t docker-dxstackstorm-release.dr-uw2.adobeitc.com/s3-data-processor:1.0.0 \
.
```

This command:
- Builds for both AMD64 (x86_64) and ARM64 architectures
- Automatically pushes to the Docker registry
- Tags the image as version 1.0.0

## Input JSON Format

Place JSON files in the `requests/` path of your S3 bucket.

**Option 1: Raw payload (simple, may break with special characters):**

```json
[
  {
    "id": "unique-request-id-1",
    "url": "https://api.example.com/endpoint",
    "method": "POST",
    "headers": {
      "Authorization": "Bearer token123",
      "Content-Type": "application/json"
    },
    "payload": {
      "key": "value"
    }
  }
]
```

**Option 2: Base64-encoded payload (recommended, prevents JSON issues):**

```json
[
  {
    "id": "unique-request-id-1",
    "url": "https://api.example.com/endpoint",
    "method": "POST",
    "headers": {
      "Authorization": "Bearer token123",
      "Content-Type": "application/json"
    },
    "payload_base64": "eyJrZXkiOiJ2YWx1ZSJ9"
  }
]
```

**Encoding payloads to base64:**

Use the provided utility script:
```bash
python examples/encode_payload.py input.json output.json
```

Or manually in Python:
```python
import base64
import json

payload = {"key": "value with\nspecial\tcharacters"}
payload_str = json.dumps(payload)
payload_base64 = base64.b64encode(payload_str.encode('utf-8')).decode('ascii')
```

**Required fields:**
- `id`: Unique identifier for the request
- `url`: Full URL including scheme (https://)
- `method`: HTTP method (GET, POST, PUT, PATCH, DELETE, etc.)

**Optional fields:**
- `headers`: Object with HTTP headers
- `payload`: Request body (raw, for simple cases)
- `payload_base64`: Base64-encoded request body (recommended for complex data)

## Output JSON Format

Results are written to `responses/` path with the same filename.

**Important:** Payloads and response bodies are base64 encoded to prevent JSON encoding issues with special characters.

```json
[
  {
    "id": "unique-request-id-1",
    "request": {
      "url": "https://api.example.com/endpoint",
      "method": "POST",
      "headers": {...},
      "payload_base64": "eyJrZXkiOiJ2YWx1ZSJ9"
    },
    "response": {
      "status_code": 200,
      "headers": {...},
      "body_base64": "eyJyZXN1bHQiOiJzdWNjZXNzIn0=",
      "content_type": "application/json",
      "success": true,
      "execution_time_ms": 245
    },
    "timestamp": "2026-01-30T10:30:45.123Z",
    "error": null
  }
]
```

**Decoding base64 data:**

Option 1 - Use the provided utility script:
```bash
python examples/decode_results.py results.json decoded_results.json
```

Option 2 - Manual decoding in Python:
```python
import base64
import json

# Decode payload
payload_json = base64.b64decode(result['request']['payload_base64']).decode('utf-8')
payload = json.loads(payload_json)

# Decode response body
body_text = base64.b64decode(result['response']['body_base64']).decode('utf-8')
# Try to parse as JSON if content_type indicates JSON
if 'application/json' in result['response']['content_type']:
    body = json.loads(body_text)
else:
    body = body_text
```

**Error example:**

```json
{
  "id": "unique-request-id-3",
  "request": {
    "url": "https://api.example.com/error",
    "method": "GET",
    "headers": {...},
    "payload_base64": null
  },
  "response": null,
  "timestamp": "2026-01-30T10:31:00.789Z",
  "error": {
    "type": "connection_error",
    "message": "Connection timeout after 30 seconds",
    "details": "requests.exceptions.Timeout: HTTPSConnectionPool(...)",
    "retry_count": 3
  }
}
```

## Setup

### Prerequisites

- Python 3.11+
- Docker (for containerization)
- Kubernetes cluster (for deployment)
- AWS S3 bucket
- AWS credentials with S3 read/write permissions

### Local Development

1. **Clone the repository:**

```bash
cd s3-data-processor
```

2. **Install dependencies:**

```bash
pip install -r requirements.txt
```

3. **Configure AWS credentials:**

```bash
# Option 1: Use AWS CLI to configure
aws configure

# Option 2: Set environment variables
export AWS_ACCESS_KEY_ID=your_access_key
export AWS_SECRET_ACCESS_KEY=your_secret_key
export AWS_DEFAULT_REGION=us-east-1
```

4. **Set required environment variables:**

```bash
export S3_BUCKET_NAME=your-bucket-name
export S3_INPUT_PREFIX=requests/
export S3_OUTPUT_PREFIX=responses/
```

5. **Run the application:**

```bash
python app.py
```

### Configuration

All configuration is done via environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `S3_BUCKET_NAME` | *required* | S3 bucket name |
| `S3_INPUT_PREFIX` | `requests/` | Input path prefix |
| `S3_OUTPUT_PREFIX` | `responses/` | Output path prefix |
| `FILE_EXTENSION` | `.json` | File extension to process |
| `S3_FILE_NAMES` | - | Comma-separated file names (bypasses S3 ListBucket if provided) |
| `REQUEST_TIMEOUT` | `30` | HTTP request timeout (seconds) |
| `MAX_RETRIES` | `3` | Maximum retry attempts |
| `LOG_LEVEL` | `INFO` | Logging level (DEBUG, INFO, WARNING, ERROR) |
| `PROCESS_PARALLEL` | `false` | Process files in parallel |
| `AWS_PROFILE` | - | AWS profile name (optional) |

## Docker

### Build the image

```bash
docker build -t s3-data-processor:latest .
```

### Run locally with Docker

```bash
docker run --rm \
  -v ~/.aws:/home/appuser/.aws:ro \
  -e S3_BUCKET_NAME=your-bucket-name \
  -e S3_INPUT_PREFIX=requests/ \
  -e S3_OUTPUT_PREFIX=responses/ \
  s3-data-processor:latest
```

### Run with Docker Compose

**Quick Start - Guided Setup:**

```bash
./setup-local.sh
```

The script will guide you through:
- Creating `.env` file
- Choosing between real AWS S3 or LocalStack
- Building the Docker image

**Manual Setup:**

1. **Create `.env` file from template:**

```bash
cp .env.example .env
```

2. **Edit `.env` file with your configuration:**

```bash
# Edit the file with your actual values
nano .env  # or use your preferred editor
```

3. **Run with real AWS S3:**

```bash
# Build and run
docker-compose up s3-processor

# Run in background
docker-compose up -d s3-processor

# View logs
docker-compose logs -f s3-processor
```

4. **Stop services:**

```bash
docker-compose down
```

## Kubernetes Deployment

### 1. Configure AWS Credentials

**Option A: Create secret from your credentials file:**

```bash
kubectl create secret generic aws-credentials \
  --from-file=credentials=$HOME/.aws/credentials \
  --namespace=default
```

**Option B: Edit and apply the secret template:**

```bash
# Edit k8s/secret.yaml with your credentials
kubectl apply -f k8s/secret.yaml
```

### 2. Configure Application Settings

Edit `k8s/configmap.yaml` to set your bucket name and other settings:

```yaml
data:
  S3_BUCKET_NAME: "your-bucket-name"
  S3_INPUT_PREFIX: "requests/"
  S3_OUTPUT_PREFIX: "responses/"
  # ... other settings
```

Apply the ConfigMap:

```bash
kubectl apply -f k8s/configmap.yaml
```

### 3. Deploy the Application

**Option A: One-time deployment:**

```bash
kubectl apply -f k8s/deployment.yaml
```

**Option B: Scheduled CronJob (recommended):**

```bash
kubectl apply -f k8s/cronjob.yaml
```

The default schedule is hourly (`0 * * * *`). Edit the schedule in `k8s/cronjob.yaml` as needed.

### 4. Verify Deployment

```bash
# Check deployment status
kubectl get deployments
kubectl get pods

# Check CronJob status
kubectl get cronjobs
kubectl get jobs

# View logs
kubectl logs -l app=s3-data-processor --tail=100

# For CronJob
kubectl logs job/s3-data-processor-cron-<job-id>
```

## Usage

### Workflow

1. **Prepare request files** (encode payloads if needed):
   ```bash
   # Optional: Encode payloads to base64 to prevent JSON issues
   python examples/encode_payload.py input.json encoded_input.json
   ```

2. **Upload request files** to S3:
   ```bash
   aws s3 cp encoded_input.json s3://your-bucket/requests/batch1.json
   # or use the example file
   aws s3 cp examples/sample_input_base64.json s3://your-bucket/requests/batch1.json
   ```

3. **Run the processor** (or wait for CronJob to trigger):
   ```bash
   # If using deployment
   kubectl delete pod -l app=s3-data-processor  # Force restart
   
   # If using CronJob
   kubectl create job --from=cronjob/s3-data-processor-cron manual-run-1
   ```

4. **Download results** from S3:
   ```bash
   aws s3 cp s3://your-bucket/responses/batch1.json ./results.json
   ```

5. **Decode results** (payloads and bodies are base64 encoded):
   ```bash
   python examples/decode_results.py results.json decoded_results.json
   ```

6. **Check logs** for summary:
   ```bash
   kubectl logs -l app=s3-data-processor --tail=50
   ```

### Example Output

```
2026-01-30 10:30:40 - Starting S3 Data Processor
2026-01-30 10:30:40 - Bucket: my-bucket
2026-01-30 10:30:40 - Input path: requests/
2026-01-30 10:30:40 - Output path: responses/
2026-01-30 10:30:41 - Found 2 JSON files to process
2026-01-30 10:30:41 - Processing file: requests/batch1.json
2026-01-30 10:30:41 - Successfully loaded 5 requests from requests/batch1.json
2026-01-30 10:30:42 - Request request-001 completed: 200 in 245ms
2026-01-30 10:30:43 - Request request-002 completed: 201 in 389ms
...
2026-01-30 10:30:50 - File processing complete: 5/5 successful, 0 failed, 8.23s
2026-01-30 10:30:55 - ============================================================
2026-01-30 10:30:55 - PROCESSING COMPLETE
2026-01-30 10:30:55 - Files processed: 2
2026-01-30 10:30:55 - Total requests: 10
2026-01-30 10:30:55 - Successful: 9
2026-01-30 10:30:55 - Failed: 1
2026-01-30 10:30:55 - ============================================================
```

## Error Handling

The application handles various error types:

### Application Errors (captured in output JSON)

- **Validation errors**: Missing fields, invalid URLs, bad HTTP methods
- **Connection errors**: DNS failures, refused connections, SSL errors
- **Timeout errors**: Request timeouts, read timeouts
- **Request errors**: Invalid JSON payloads, encoding issues

### API Errors (captured in output JSON)

- **4xx errors**: Client errors (no retry)
- **5xx errors**: Server errors (automatic retry with backoff)

### Critical Errors (application exits)

- S3 access/permission errors
- Input file not found
- Unable to write output

### Retry Logic

- Automatic retry for: network errors, timeouts, 5xx responses
- Retry attempts: 3 (configurable)
- Backoff: exponential (1s, 2s, 4s)
- No retry for: 4xx errors, validation errors

## File Structure

```
s3-data-processor/
├── app.py                        # Main application with S3 operations and API calling
├── config.py                     # Configuration management
├── requirements.txt              # Python dependencies (boto3, requests)
├── Dockerfile                    # Multi-stage Docker build with security best practices
├── .dockerignore                 # Docker build exclusions
├── .gitignore                    # Git exclusions
├── README.md                     # Comprehensive documentation
├── k8s/
│   ├── configmap.yaml           # Application configuration
│   ├── secret.yaml              # AWS credentials template
│   ├── deployment.yaml          # Kubernetes deployment
│   └── cronjob.yaml             # Scheduled execution option
└── examples/
    ├── sample_input.json        # Example input with raw payloads
    ├── sample_input_base64.json # Example input with base64-encoded payloads
    ├── encode_payload.py        # Utility to encode payloads to base64
    └── decode_results.py        # Utility to decode base64-encoded results
```

## Security

- Container runs as non-root user (UID 1000)
- AWS credentials mounted as read-only Kubernetes secret
- Sensitive headers (Authorization, API keys) are masked in logs
- Multi-stage Docker build for smaller attack surface
- Security contexts with dropped capabilities

## Troubleshooting

### Application won't start

```bash
# Check pod status
kubectl describe pod -l app=s3-data-processor

# Check logs
kubectl logs -l app=s3-data-processor
```

Common issues:
- Missing `S3_BUCKET_NAME` environment variable
- Invalid AWS credentials
- Incorrect secret mounting

### No files processed

Check that:
- Files exist in the correct S3 path (`requests/`)
- Files have `.json` extension
- S3 bucket name is correct in ConfigMap
- AWS credentials have S3 read permissions

### API requests failing

Check the output JSON for error details:
- `validation_error`: Fix request format
- `connection_error`: Check network/DNS
- `timeout_error`: Increase `REQUEST_TIMEOUT`
- `api_error`: Check API endpoint and credentials

### Permission errors

**If you have full S3 permissions:**

Ensure AWS credentials have:
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject",
        "s3:ListBucket"
      ],
      "Resource": [
        "arn:aws:s3:::your-bucket-name",
        "arn:aws:s3:::your-bucket-name/*"
      ]
    }
  ]
}
```

**If you don't have s3:ListBucket permission:**

Set the `S3_FILE_NAMES` environment variable with comma-separated file names:

```bash
# In .env file
S3_FILE_NAMES=grafana_request.json,batch1.json,batch2.json
```

This bypasses the need for `s3:ListBucket` permission. You only need:
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject"
      ],
      "Resource": [
        "arn:aws:s3:::your-bucket-name/*"
      ]
    }
  ]
}
```

## Development

### Running tests

```bash
# Install dev dependencies
pip install pytest pytest-cov

# Run tests (not included, add as needed)
pytest tests/
```

### Building for different architectures

```bash
# Build for ARM64 (Apple Silicon, AWS Graviton)
docker buildx build --platform linux/arm64 -t s3-data-processor:arm64 .

# Build for AMD64
docker buildx build --platform linux/amd64 -t s3-data-processor:amd64 .
```

## License

MIT

## Contributing

Contributions welcome! Please open an issue or submit a pull request.
