"""
Configuration management for S3 Data Processor.
Reads environment variables and provides configuration values.
"""
import os
from typing import Optional


class Config:
    """Application configuration loaded from environment variables."""
    
    def __init__(self):
        # S3 Configuration
        self.s3_bucket_name: str = self._get_required_env("S3_BUCKET_NAME")
        self.s3_input_prefix: str = os.getenv("S3_INPUT_PREFIX", "requests/")
        self.s3_output_prefix: str = os.getenv("S3_OUTPUT_PREFIX", "responses/")
        self.file_extension: str = os.getenv("FILE_EXTENSION", ".json")
        
        # File names (comma-separated list, bypasses S3 ListBucket if provided)
        self.s3_file_names: Optional[str] = os.getenv("S3_FILE_NAMES")
        
        # Request Configuration
        self.request_timeout: int = int(os.getenv("REQUEST_TIMEOUT", "30"))
        self.max_retries: int = int(os.getenv("MAX_RETRIES", "3"))
        
        # Logging Configuration
        self.log_level: str = os.getenv("LOG_LEVEL", "INFO")
        
        # Processing Configuration
        self.process_parallel: bool = os.getenv("PROCESS_PARALLEL", "false").lower() == "true"
        
        # AWS Configuration (optional, boto3 will use default credential chain)
        self.aws_profile: Optional[str] = os.getenv("AWS_PROFILE")
        self.aws_endpoint_url: Optional[str] = os.getenv("AWS_ENDPOINT_URL")  # For LocalStack testing
        
    def _get_required_env(self, key: str) -> str:
        """Get required environment variable or raise error."""
        value = os.getenv(key)
        if value is None:
            raise ValueError(f"Required environment variable {key} is not set")
        return value
    
    def validate(self) -> None:
        """Validate configuration values."""
        if self.request_timeout <= 0:
            raise ValueError("REQUEST_TIMEOUT must be positive")
        if self.max_retries < 0:
            raise ValueError("MAX_RETRIES must be non-negative")
        if not self.s3_input_prefix.endswith('/'):
            self.s3_input_prefix += '/'
        if not self.s3_output_prefix.endswith('/'):
            self.s3_output_prefix += '/'
        if not self.file_extension.startswith('.'):
            self.file_extension = '.' + self.file_extension
