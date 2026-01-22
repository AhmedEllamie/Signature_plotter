#!/usr/bin/env python3
"""
Script to decode base64 payloads from extracted requests
"""
import base64
import sys

def decode_base64_payloads():
    """Decode base64 payloads found in the requests"""
    
    payloads = [
        ("Request #1 from test1.pcapng", "LUU5RDUtNEM0OUVGNDhDOTA2L6APlRMcRGVFO8F7fDzM0kwMYOgY9A=="),
        ("Request #1 from test1_repeatedthelast.pcapng", "LUU5RDUtNEM0OUVGNDhDOepbiq2BaL17VII99lHUoZjj7s9nWztl9w=="),
    ]
    
    print("="*80)
    print("BASE64 PAYLOAD DECODING")
    print("="*80)
    print()
    
    for name, payload in payloads:
        print(f"--- {name} ---")
        print(f"Original Base64: {payload}")
        print()
        
        try:
            decoded = base64.b64decode(payload)
            print(f"Decoded (hex): {decoded.hex()}")
            print()
            
            # Try to decode as UTF-8
            try:
                decoded_text = decoded.decode('utf-8')
                print(f"Decoded (UTF-8): {decoded_text}")
            except UnicodeDecodeError:
                print("Decoded (UTF-8): [Not valid UTF-8]")
                # Try to extract readable ASCII parts
                readable_parts = []
                for byte in decoded:
                    if 32 <= byte <= 126:  # Printable ASCII
                        readable_parts.append(chr(byte))
                    else:
                        readable_parts.append('.')
                readable_str = ''.join(readable_parts)
                if any(c.isalnum() for c in readable_str):
                    print(f"Decoded (ASCII printable chars): {readable_str}")
            
            # Try to decode as ASCII
            try:
                decoded_ascii = decoded.decode('ascii')
                print(f"Decoded (ASCII): {decoded_ascii}")
            except UnicodeDecodeError:
                print("Decoded (ASCII): [Not valid ASCII]")
            
            print()
            print("-"*80)
            print()
        except Exception as e:
            print(f"Error decoding: {e}")
            print()
    
    # Handle the large payload from Request #3
    print("--- Request #3 from test1.pcapng (Large payload) ---")
    print("Note: This payload is very large. Reading from extracted file...")
    print()
    
    try:
        with open('test1_extracted_requests.txt', 'r', encoding='utf-8') as f:
            content = f.read()
            # Extract the base64 payload
            if 'Body:' in content:
                parts = content.split('Body:')
                if len(parts) > 2:
                    # Get the third body (Request #3)
                    body_text = parts[2].strip()
                    # Remove any leading/trailing whitespace and get first line
                    lines = body_text.split('\n')
                    if lines:
                        base64_payload = lines[0].strip()
                        if base64_payload:
                            print(f"Base64 length: {len(base64_payload)} characters")
                            print(f"First 100 chars: {base64_payload[:100]}...")
                            print()
                            
                            try:
                                decoded = base64.b64decode(base64_payload)
                                print(f"Decoded length: {len(decoded)} bytes")
                                print(f"Decoded (hex, first 200 chars): {decoded.hex()[:200]}...")
                                print()
                                
                                # Try to find readable strings
                                try:
                                    decoded_text = decoded.decode('utf-8', errors='ignore')
                                    readable = ''.join(c if c.isprintable() or c.isspace() else '.' for c in decoded_text)
                                    print(f"Decoded (readable chars, first 500): {readable[:500]}...")
                                except:
                                    pass
                            except Exception as e:
                                print(f"Error decoding large payload: {e}")
    except Exception as e:
        print(f"Error reading file: {e}")

if __name__ == '__main__':
    import os
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    decode_base64_payloads()
