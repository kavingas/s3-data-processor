#!/usr/bin/env python3
"""
S3 Data Processor - Main Application
Reads JSON files from S3, makes API calls, and writes results back to S3.
"""
import base64
import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import boto3
import requests
from botocore.exceptions import ClientError, NoCredentialsError

from config import Config


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)


class S3DataProcessor:
    """Main processor class for handling S3 files and API requests."""
    
    def __init__(self, config: Config):
        self.config = config
        self.s3_client = None
        self._initialize_s3_client()
        
    def _initialize_s3_client(self):
        """Initialize S3 client with appropriate credentials."""
        try:
            # Check for custom endpoint (e.g., LocalStack)
            endpoint_url = self.config.aws_endpoint_url
            
            if self.config.aws_profile:
                session = boto3.Session(profile_name=self.config.aws_profile)
                if endpoint_url:
                    self.s3_client = session.client('s3', endpoint_url=endpoint_url)
                else:
                    self.s3_client = session.client('s3')
            else:
                if endpoint_url:
                    self.s3_client = boto3.client('s3', endpoint_url=endpoint_url)
                else:
                    self.s3_client = boto3.client('s3')
            
            if endpoint_url:
                logger.info(f"S3 client initialized with custom endpoint: {endpoint_url}")
            else:
                logger.info("S3 client initialized successfully")
        except NoCredentialsError:
            logger.error("AWS credentials not found")
            raise
        except Exception as e:
            logger.error(f"Failed to initialize S3 client: {e}")
            raise
    
    def list_json_files(self) -> List[str]:
        """
        List all JSON files to process.
        If S3_FILE_NAMES is provided, uses those files directly (no S3 ListBucket needed).
        Otherwise, lists files from the S3 input prefix.
        """
        # Check if file names are provided in environment variable
        if self.config.s3_file_names:
            logger.info("Using file names from S3_FILE_NAMES environment variable")
            
            # Parse comma-separated file names
            file_names = [name.strip() for name in self.config.s3_file_names.split(',') if name.strip()]
            
            # Construct full S3 keys with prefix
            files = []
            for name in file_names:
                # Add prefix if not already included
                if name.startswith(self.config.s3_input_prefix):
                    files.append(name)
                else:
                    files.append(self.config.s3_input_prefix + name)
            
            logger.info(f"Processing {len(files)} files from environment variable: {files}")
            return files
        
        # Fall back to listing S3 bucket (requires s3:ListBucket permission)
        try:
            logger.info(f"Listing files in s3://{self.config.s3_bucket_name}/{self.config.s3_input_prefix}")
            
            paginator = self.s3_client.get_paginator('list_objects_v2')
            pages = paginator.paginate(
                Bucket=self.config.s3_bucket_name,
                Prefix=self.config.s3_input_prefix
            )
            
            files = []
            for page in pages:
                if 'Contents' not in page:
                    continue
                for obj in page['Contents']:
                    key = obj['Key']
                    # Skip directories and non-matching extensions
                    if key.endswith('/') or not key.endswith(self.config.file_extension):
                        continue
                    files.append(key)
            
            logger.info(f"Found {len(files)} JSON files to process")
            return files
        
        except ClientError as e:
            logger.error(f"Failed to list S3 files: {e}")
            logger.error("Hint: If you don't have s3:ListBucket permission, set S3_FILE_NAMES environment variable")
            raise
    
    def download_json_file(self, s3_key: str) -> List[Dict[str, Any]]:
        """Download and parse JSON file from S3."""
        try:
            logger.info(f"Downloading file: {s3_key}")
            response = self.s3_client.get_object(
                Bucket=self.config.s3_bucket_name,
                Key=s3_key
            )
            content = response['Body'].read().decode('utf-8')
            data = json.loads(content)
            
            if not isinstance(data, list):
                raise ValueError(f"Expected JSON array in {s3_key}, got {type(data)}")
            
            logger.info(f"Successfully loaded {len(data)} requests from {s3_key}")
            return data
        
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in {s3_key}: {e}")
            raise
        except ClientError as e:
            logger.error(f"Failed to download {s3_key}: {e}")
            raise
    
    def upload_json_file(self, s3_key: str, data: List[Dict[str, Any]]) -> None:
        """Upload JSON data to S3."""
        try:
            logger.info(f"Uploading results to: {s3_key}")
            json_content = json.dumps(data, separators=(',', ':'), ensure_ascii=False)
            
            self.s3_client.put_object(
                Bucket=self.config.s3_bucket_name,
                Key=s3_key,
                Body=json_content.encode('utf-8'),
                ContentType='application/json'
            )
            logger.info(f"Successfully uploaded {len(data)} results to {s3_key}")
        
        except ClientError as e:
            logger.error(f"Failed to upload {s3_key}: {e}")
            raise
    
    def validate_request(self, request: Dict[str, Any]) -> Optional[Dict[str, str]]:
        """
        Validate a request object.
        Returns error dict if invalid, None if valid.
        """
        # Check required fields
        if 'id' not in request:
            return {
                "type": "validation_error",
                "message": "Invalid request configuration",
                "details": "Missing required field: 'id'"
            }
        
        if 'url' not in request:
            return {
                "type": "validation_error",
                "message": "Invalid request configuration",
                "details": "Missing required field: 'url'"
            }
        
        if 'method' not in request:
            return {
                "type": "validation_error",
                "message": "Invalid request configuration",
                "details": "Missing required field: 'method'"
            }
        
        # Validate HTTP method
        valid_methods = ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS']
        if request['method'].upper() not in valid_methods:
            return {
                "type": "validation_error",
                "message": "Invalid HTTP method",
                "details": f"Method '{request['method']}' not in {valid_methods}"
            }
        
        # Validate URL format
        try:
            result = urlparse(request['url'])
            if not all([result.scheme, result.netloc]):
                return {
                    "type": "validation_error",
                    "message": "Invalid URL format",
                    "details": f"URL must include scheme and domain: {request['url']}"
                }
        except Exception as e:
            return {
                "type": "validation_error",
                "message": "Malformed URL",
                "details": str(e)
            }
        
        return None
    
    def _encode_base64(self, data: Any) -> Optional[str]:
        """
        Encode data to base64 string to avoid JSON encoding issues.
        Returns None if data is None.
        """
        if data is None:
            return None
        
        try:
            # Convert to JSON string first if not already a string
            if isinstance(data, (dict, list)):
                data_str = json.dumps(data, separators=(',', ':'), ensure_ascii=False)
            else:
                data_str = str(data)
            
            # Encode to base64
            encoded_bytes = base64.b64encode(data_str.encode('utf-8'))
            return encoded_bytes.decode('ascii')
        except Exception as e:
            logger.warning(f"Failed to base64 encode data: {e}")
            return str(data)
    
    def _decode_base64(self, encoded_str: Optional[str]) -> Any:
        """
        Decode base64 string back to original data.
        Returns None if input is None.
        """
        if encoded_str is None:
            return None
        
        try:
            decoded_bytes = base64.b64decode(encoded_str)
            decoded_str = decoded_bytes.decode('utf-8')
            
            # Try to parse as JSON
            try:
                return json.loads(decoded_str)
            except json.JSONDecodeError:
                # Return as string if not valid JSON
                return decoded_str
        except Exception as e:
            logger.warning(f"Failed to base64 decode data: {e}")
            return encoded_str
    
    def make_api_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """
        Make an HTTP request with retry logic.
        Returns a result dict with response or error information.
        Note: Payload and response body are base64 encoded to avoid JSON issues.
        
        Input can have either:
        - 'payload': raw payload (will be encoded in output)
        - 'payload_base64': base64-encoded payload (will be decoded for request, kept encoded in output)
        """
        request_id = request.get('id', 'unknown')
        url = request['url']
        method = request['method'].upper()
        headers = request.get('headers', {})
        
        # Handle both payload formats
        payload_base64 = request.get('payload_base64')
        payload_raw = request.get('payload')
        
        if payload_base64:
            # Decode base64 payload for the actual request
            payload = self._decode_base64(payload_base64)
            # Keep the base64 version for output
            payload_for_output = payload_base64
        elif payload_raw:
            # Use raw payload and encode for output
            payload = payload_raw
            payload_for_output = self._encode_base64(payload_raw)
        else:
            payload = None
            payload_for_output = None
        
        result = {
            "id": request_id,
            "request": {
                "url": url,
                "method": method,
                "headers": self._mask_sensitive_headers(headers),
                "payload_base64": payload_for_output
            },
            "response": None,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "error": None
        }
        
        # Validate request first
        validation_error = self.validate_request(request)
        if validation_error:
            result["error"] = validation_error
            logger.warning(f"Request {request_id} validation failed: {validation_error['message']}")
            return result
        
        # Attempt request with retries
        retry_count = 0
        last_exception = None
        
        for attempt in range(self.config.max_retries + 1):
            try:
                start_time = time.time()
                
                # Make the HTTP request
                response = requests.request(
                    method=method,
                    url=url,
                    headers=headers,
                    json=payload if method in ['POST', 'PUT', 'PATCH'] and payload else None,
                    timeout=self.config.request_timeout
                )
                
                execution_time_ms = int((time.time() - start_time) * 1000)
                
                # Get raw response body
                response_body = response.text
                
                # Build response object with base64 encoded body
                result["response"] = {
                    "status_code": response.status_code,
                    "headers": dict(response.headers),
                    "body_base64": self._encode_base64(response_body),
                    "content_type": response.headers.get('Content-Type', 'unknown'),
                    "success": 200 <= response.status_code < 300,
                    "execution_time_ms": execution_time_ms
                }
                
                # Log API errors (4xx, 5xx) but don't retry 4xx
                if response.status_code >= 400:
                    result["error"] = {
                        "type": "api_error",
                        "message": f"API returned error status code: {response.status_code}"
                    }
                    
                    # Retry on 5xx errors
                    if response.status_code >= 500 and attempt < self.config.max_retries:
                        retry_count = attempt + 1
                        wait_time = 2 ** attempt  # Exponential backoff: 1s, 2s, 4s
                        logger.warning(f"Request {request_id} got {response.status_code}, retrying in {wait_time}s (attempt {retry_count + 1}/{self.config.max_retries + 1})")
                        time.sleep(wait_time)
                        continue
                    
                    if response.status_code >= 500:
                        result["error"]["retry_count"] = retry_count
                
                logger.info(f"Request {request_id} completed: {response.status_code} in {execution_time_ms}ms")
                return result
            
            except requests.exceptions.Timeout as e:
                last_exception = e
                retry_count = attempt
                if attempt < self.config.max_retries:
                    wait_time = 2 ** attempt
                    logger.warning(f"Request {request_id} timed out, retrying in {wait_time}s (attempt {attempt + 1}/{self.config.max_retries + 1})")
                    time.sleep(wait_time)
                else:
                    result["error"] = {
                        "type": "timeout_error",
                        "message": f"Connection timeout after {self.config.request_timeout} seconds",
                        "details": str(e),
                        "retry_count": retry_count
                    }
                    logger.error(f"Request {request_id} failed after {retry_count + 1} attempts: timeout")
            
            except requests.exceptions.ConnectionError as e:
                last_exception = e
                retry_count = attempt
                if attempt < self.config.max_retries:
                    wait_time = 2 ** attempt
                    logger.warning(f"Request {request_id} connection failed, retrying in {wait_time}s (attempt {attempt + 1}/{self.config.max_retries + 1})")
                    time.sleep(wait_time)
                else:
                    result["error"] = {
                        "type": "connection_error",
                        "message": "Connection failed",
                        "details": str(e),
                        "retry_count": retry_count
                    }
                    logger.error(f"Request {request_id} failed after {retry_count + 1} attempts: connection error")
            
            except requests.exceptions.RequestException as e:
                last_exception = e
                result["error"] = {
                    "type": "request_error",
                    "message": "Request processing error",
                    "details": str(e),
                    "retry_count": attempt
                }
                logger.error(f"Request {request_id} failed: {e}")
                break
            
            except Exception as e:
                last_exception = e
                result["error"] = {
                    "type": "unknown_error",
                    "message": "Unexpected error during request",
                    "details": str(e),
                    "retry_count": attempt
                }
                logger.error(f"Request {request_id} failed with unexpected error: {e}")
                break
        
        return result
    
    def _mask_sensitive_headers(self, headers: Dict[str, str]) -> Dict[str, str]:
        """Mask sensitive header values for logging."""
        sensitive_keys = ['authorization', 'x-api-key', 'api-key', 'token']
        masked_headers = {}
        
        for key, value in headers.items():
            if key.lower() in sensitive_keys:
                masked_headers[key] = "***MASKED***"
            else:
                masked_headers[key] = value
        
        return masked_headers
    
    def process_file(self, input_key: str) -> Dict[str, Any]:
        """
        Process a single JSON file: read requests, execute them, write results.
        Returns summary statistics.
        """
        logger.info(f"Processing file: {input_key}")
        start_time = time.time()
        
        try:
            # Download and parse input file
            requests_data = self.download_json_file(input_key)
            total_requests = len(requests_data)
            
            # Process each request
            results = []
            successful = 0
            failed = 0
            
            for idx, request in enumerate(requests_data, 1):
                logger.info(f"Processing request {idx}/{total_requests}")
                result = self.make_api_request(request)
                results.append(result)
                
                if result.get("error") is None:
                    successful += 1
                else:
                    failed += 1
            
            # Generate output filename (same as input but in different path)
            filename = input_key.replace(self.config.s3_input_prefix, '', 1)
            output_key = self.config.s3_output_prefix + filename
            
            # Upload results
            self.upload_json_file(output_key, results)
            
            processing_time = time.time() - start_time
            
            summary = {
                "input_file": input_key,
                "output_file": output_key,
                "total_requests": total_requests,
                "successful": successful,
                "failed": failed,
                "processing_time_seconds": round(processing_time, 2)
            }
            
            logger.info(f"File processing complete: {successful}/{total_requests} successful, {failed} failed, {processing_time:.2f}s")
            return summary
        
        except Exception as e:
            logger.error(f"Failed to process file {input_key}: {e}")
            return {
                "input_file": input_key,
                "error": str(e),
                "processing_time_seconds": time.time() - start_time
            }
    
    def run(self) -> int:
        """
        Main execution method.
        Returns exit code: 0 for success, 1 for errors.
        """
        logger.info("Starting S3 Data Processor")
        logger.info(f"Bucket: {self.config.s3_bucket_name}")
        logger.info(f"Input path: {self.config.s3_input_prefix}")
        logger.info(f"Output path: {self.config.s3_output_prefix}")
        
        try:
            # List all JSON files
            files = self.list_json_files()
            
            if not files:
                logger.warning("No JSON files found to process")
                return 0
            
            # Process each file
            file_summaries = []
            total_requests = 0
            total_successful = 0
            total_failed = 0
            
            for file_key in files:
                summary = self.process_file(file_key)
                file_summaries.append(summary)
                
                if "error" not in summary:
                    total_requests += summary["total_requests"]
                    total_successful += summary["successful"]
                    total_failed += summary["failed"]
            
            # Log overall summary
            logger.info("=" * 60)
            logger.info("PROCESSING COMPLETE")
            logger.info(f"Files processed: {len(files)}")
            logger.info(f"Total requests: {total_requests}")
            logger.info(f"Successful: {total_successful}")
            logger.info(f"Failed: {total_failed}")
            logger.info("=" * 60)
            
            # Return error code if any requests failed
            return 1 if total_failed > 0 else 0
        
        except Exception as e:
            logger.error(f"Critical error: {e}", exc_info=True)
            return 1


def main():
    """Main entry point."""
    try:
        # Load configuration
        config = Config()
        config.validate()
        
        # Set logging level
        logging.getLogger().setLevel(config.log_level)
        
        # Run processor
        processor = S3DataProcessor(config)
        exit_code = processor.run()
        
        sys.exit(exit_code)
    
    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
