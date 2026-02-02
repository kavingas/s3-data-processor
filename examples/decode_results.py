#!/usr/bin/env python3
"""
Utility script to decode base64-encoded results from S3 Data Processor.
Converts payload_base64 and body_base64 back to readable format.

Usage:
    python decode_results.py input_results.json output_decoded.json
"""
import base64
import json
import sys


def decode_base64(encoded_str):
    """Decode base64 string to original data."""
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
        print(f"Warning: Failed to decode base64: {e}", file=sys.stderr)
        return encoded_str


def decode_result(result):
    """Decode a single result object."""
    decoded = result.copy()
    
    # Decode request payload
    if 'request' in decoded and 'payload_base64' in decoded['request']:
        payload_base64 = decoded['request'].pop('payload_base64')
        decoded['request']['payload'] = decode_base64(payload_base64)
    
    # Decode response body
    if 'response' in decoded and decoded['response'] is not None:
        if 'body_base64' in decoded['response']:
            body_base64 = decoded['response'].pop('body_base64')
            decoded['response']['body'] = decode_base64(body_base64)
    
    return decoded


def main():
    if len(sys.argv) < 2:
        print("Usage: python decode_results.py <input_file.json> [output_file.json]")
        print("If output_file is not provided, prints to stdout")
        sys.exit(1)
    
    input_file = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) > 2 else None
    
    # Read input file
    try:
        with open(input_file, 'r') as f:
            results = json.load(f)
    except FileNotFoundError:
        print(f"Error: File not found: {input_file}", file=sys.stderr)
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON in {input_file}: {e}", file=sys.stderr)
        sys.exit(1)
    
    # Decode all results
    if isinstance(results, list):
        decoded_results = [decode_result(r) for r in results]
    else:
        decoded_results = decode_result(results)
    
    # Write output
    if output_file:
        with open(output_file, 'w') as f:
            json.dump(decoded_results, f, indent=2, ensure_ascii=False)
        print(f"Decoded results written to: {output_file}")
    else:
        print(json.dumps(decoded_results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
