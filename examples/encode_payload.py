#!/usr/bin/env python3
"""
Utility script to encode payloads in input JSON files to base64.
Converts 'payload' fields to 'payload_base64' to prevent JSON encoding issues.

Usage:
    python encode_payload.py input.json output.json
"""
import base64
import json
import sys


def encode_base64(data):
    """Encode data to base64 string."""
    if data is None:
        return None
    
    # Convert to JSON string if dict/list
    if isinstance(data, (dict, list)):
        data_str = json.dumps(data, ensure_ascii=False)
    else:
        data_str = str(data)
    
    # Encode to base64
    encoded_bytes = base64.b64encode(data_str.encode('utf-8'))
    return encoded_bytes.decode('ascii')


def encode_request(request):
    """Convert payload to payload_base64 in a request object."""
    encoded = request.copy()
    
    # If has raw payload, encode it
    if 'payload' in encoded:
        payload = encoded.pop('payload')
        encoded['payload_base64'] = encode_base64(payload)
    
    return encoded


def main():
    if len(sys.argv) < 2:
        print("Usage: python encode_payload.py <input_file.json> [output_file.json]")
        print("If output_file is not provided, prints to stdout")
        sys.exit(1)
    
    input_file = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) > 2 else None
    
    # Read input file
    try:
        with open(input_file, 'r') as f:
            requests = json.load(f)
    except FileNotFoundError:
        print(f"Error: File not found: {input_file}", file=sys.stderr)
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON in {input_file}: {e}", file=sys.stderr)
        sys.exit(1)
    
    # Encode all payloads
    if isinstance(requests, list):
        encoded_requests = [encode_request(r) for r in requests]
    else:
        encoded_requests = encode_request(requests)
    
    # Write output
    if output_file:
        with open(output_file, 'w') as f:
            json.dump(encoded_requests, f, indent=2, ensure_ascii=False)
        print(f"Encoded requests written to: {output_file}")
    else:
        print(json.dumps(encoded_requests, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
