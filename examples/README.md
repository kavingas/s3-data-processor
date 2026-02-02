# Examples Directory

This directory contains example input files for the S3 Data Processor.

## Files

### 1. `sample_input.json`
Basic example with raw payloads (not base64 encoded).
- 5 sample requests to public APIs
- Good for simple testing

### 2. `sample_input_base64.json`
Example with base64-encoded payloads.
- Shows how to handle complex data with special characters
- Recommended format for production use

### 3. `grafana_request.json`
Real-world example: Grafana Prometheus API request.
- Converted from curl command
- Includes all headers, cookies, and authentication
- Base64-encoded payload with 3 Prometheus queries
- Demonstrates handling of complex enterprise API calls

### 4. `encode_payload.py`
Utility to convert raw payloads to base64 format.

**Usage:**
```bash
python encode_payload.py input.json output.json
```

### 5. `decode_results.py`
Utility to decode base64-encoded results back to readable format.

**Usage:**
```bash
python decode_results.py results.json decoded_results.json
```

## Using the Examples

### Test with S3

1. Upload to S3:
```bash
aws s3 cp examples/sample_input.json s3://your-bucket/requests/test1.json
```

2. Run the processor:
```bash
python app.py
# or with Docker
docker-compose up s3-processor
```

3. Download results:
```bash
aws s3 cp s3://your-bucket/responses/test1.json ./results.json
python examples/decode_results.py results.json decoded_results.json
```

### Test with LocalStack (Local)

1. Start LocalStack:
```bash
docker-compose up localstack -d
```

2. Create bucket and upload:
```bash
aws --endpoint-url=http://localhost:4566 s3 mb s3://test-bucket
aws --endpoint-url=http://localhost:4566 s3 cp examples/grafana_request.json s3://test-bucket/requests/
```

3. Run processor:
```bash
docker-compose --profile local up s3-processor-local
```

4. Check results:
```bash
aws --endpoint-url=http://localhost:4566 s3 cp s3://test-bucket/responses/grafana_request.json ./results.json
python examples/decode_results.py results.json decoded_results.json
```

## Creating Your Own Requests

### From curl Command

If you have a curl command, you can convert it to JSON format:

1. Copy the curl command to a file
2. Extract:
   - URL (from the first line)
   - Method (GET, POST, etc. - POST if `--data` or `--data-raw` is present)
   - Headers (all `-H` lines)
   - Cookies (convert `-b` to `cookie` header)
   - Payload (from `--data-raw` or `--data`)

3. Encode the payload to base64:
```bash
python examples/encode_payload.py your_input.json your_input_base64.json
```

### Manual Creation

Create a JSON array with request objects:

```json
[
  {
    "id": "unique-id",
    "url": "https://api.example.com/endpoint",
    "method": "POST",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "Bearer your-token"
    },
    "payload_base64": "base64_encoded_payload_here"
  }
]
```

## Notes

- **Security**: The `grafana_request.json` contains example cookies/tokens. Replace with your actual credentials before use.
- **Base64**: Always use base64 encoding for payloads with special characters, complex JSON, or production use.
- **Headers**: Sensitive headers (Authorization, Cookie) are masked in output logs but sent in actual requests.
