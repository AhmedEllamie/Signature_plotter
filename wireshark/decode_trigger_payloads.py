#!/usr/bin/env python3
"""
Decode the base64 payloads from cgi_bin requests to understand the trigger
"""
import base64
import os

def decode_and_compare():
    """Decode both cgi_bin payloads and compare them"""
    
    # Payloads from the captures
    test1_payload = "LUU5RDUtNEM0OUVGNDhDOTA2L6APlRMcRGVFO8F7fDzM0kwMYOgY9A=="
    repeated_payload = "LUU5RDUtNEM0OUVGNDhDOepbiq2BaL17VII99lHUoZjj7s9nWztl9w=="
    
    print("="*80)
    print("DECODING CGI_BIN PAYLOADS")
    print("="*80)
    
    print("\n1. test1.pcapng - Initial cgi_bin request:")
    print("-"*80)
    print(f"Base64: {test1_payload}")
    try:
        decoded1 = base64.b64decode(test1_payload)
        print(f"Decoded (hex): {decoded1.hex()}")
        print(f"Decoded length: {len(decoded1)} bytes")
        
        # Try to decode as text
        try:
            text1 = decoded1.decode('utf-8', errors='ignore')
            print(f"Decoded (UTF-8): {text1}")
        except:
            print("Decoded (UTF-8): [Not valid UTF-8]")
        
        # Show ASCII representation
        ascii1 = ''.join(chr(b) if 32 <= b <= 126 else '.' for b in decoded1)
        print(f"Decoded (ASCII chars): {ascii1}")
    except Exception as e:
        print(f"Error decoding: {e}")
    
    print("\n2. test1_repeatedthelast.pcapng - Repeat last cgi_bin request:")
    print("-"*80)
    print(f"Base64: {repeated_payload}")
    try:
        decoded2 = base64.b64decode(repeated_payload)
        print(f"Decoded (hex): {decoded2.hex()}")
        print(f"Decoded length: {len(decoded2)} bytes")
        
        # Try to decode as text
        try:
            text2 = decoded2.decode('utf-8', errors='ignore')
            print(f"Decoded (UTF-8): {text2}")
        except:
            print("Decoded (UTF-8): [Not valid UTF-8]")
        
        # Show ASCII representation
        ascii2 = ''.join(chr(b) if 32 <= b <= 126 else '.' for b in decoded2)
        print(f"Decoded (ASCII chars): {ascii2}")
    except Exception as e:
        print(f"Error decoding: {e}")
    
    # Compare
    print("\n" + "="*80)
    print("COMPARISON")
    print("="*80)
    
    try:
        decoded1 = base64.b64decode(test1_payload)
        decoded2 = base64.b64decode(repeated_payload)
        
        print(f"\nLength difference: {len(decoded1)} vs {len(decoded2)} bytes")
        
        # Find differences
        min_len = min(len(decoded1), len(decoded2))
        differences = []
        for i in range(min_len):
            if decoded1[i] != decoded2[i]:
                differences.append(i)
        
        print(f"Byte differences: {len(differences)} positions")
        if differences:
            print(f"First 10 differences at positions: {differences[:10]}")
            print("\nBytes at first difference:")
            idx = differences[0]
            print(f"  test1:     0x{decoded1[idx]:02x} ({decoded1[idx]}) '{chr(decoded1[idx]) if 32 <= decoded1[idx] <= 126 else '.'}'")
            print(f"  repeated:  0x{decoded2[idx]:02x} ({decoded2[idx]}) '{chr(decoded2[idx]) if 32 <= decoded2[idx] <= 126 else '.'}'")
        
        # Check if they start the same
        if decoded1[:10] == decoded2[:10]:
            print("\n✓ First 10 bytes are IDENTICAL")
            print("  This suggests they might be the same command type with different parameters")
        
        # Look for patterns
        print("\nPattern analysis:")
        ascii1 = ''.join(chr(b) if 32 <= b <= 126 else '.' for b in decoded1)
        ascii2 = ''.join(chr(b) if 32 <= b <= 126 else '.' for b in decoded2)
        
        if '-E9D5-4C49EF48C9' in ascii1 and '-E9D5-4C49EF48C9' in ascii2:
            print("  Both contain '-E9D5-4C49EF48C9' pattern (likely device ID or command prefix)")
        
        # Check if one might be a "repeat" command
        if any(c in ascii2.lower() for c in ['r', 'e', 'p', 'e', 'a', 't', 'l', 'a', 's', 't']):
            print("  Repeated payload might contain 'repeat' or 'last' keywords")
    except Exception as e:
        print(f"Error comparing: {e}")
    
    print("\n" + "="*80)
    print("CONCLUSION")
    print("="*80)
    print("\nThe 'repeated last' trigger is:")
    print("  POST /kvenjoyweb/cgi_bin")
    print("  Host: 154.85.41.14 (external server)")
    print("  Body: Base64 encoded payload (different from initial request)")
    print("\nThis external server likely:")
    print("  1. Acts as a controller/proxy")
    print("  2. Sends commands to the printer")
    print("  3. The different payload contains the 'repeat last' instruction")
    print("\nTo trigger printing, you may need to:")
    print("  1. Send the same POST /kvenjoyweb/cgi_bin request")
    print("  2. Use the payload from test1_repeatedthelast.pcapng")
    print("  3. Or the printer might be configured to listen to this external server")

if __name__ == '__main__':
    decode_and_compare()
