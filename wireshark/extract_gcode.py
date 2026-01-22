#!/usr/bin/env python3
"""
Script to extract G-code from pcapng files
"""
import base64
import re
import os
from scapy.all import rdpcap, IP, TCP, Raw

def extract_gcode_from_payload(data):
    """Extract G-code from binary or text data"""
    gcode_patterns = []
    
    # Try to decode as text
    try:
        text = data.decode('utf-8', errors='ignore')
        # Look for G-code commands (G followed by numbers, M commands, etc.)
        gcode_lines = []
        for line in text.split('\n'):
            line = line.strip()
            # Match G-code patterns: G0, G1, G28, M104, M140, etc.
            if re.search(r'^[GM]\d+', line) or re.search(r'[GM]\d+', line):
                gcode_lines.append(line)
        if gcode_lines:
            gcode_patterns.extend(gcode_lines)
    except:
        pass
    
    # Also search in hex representation
    hex_str = data.hex()
    # Look for ASCII patterns in hex that might be G-code
    ascii_chars = []
    for i in range(0, len(hex_str), 2):
        if i+1 < len(hex_str):
            byte_val = int(hex_str[i:i+2], 16)
            if 32 <= byte_val <= 126:  # Printable ASCII
                ascii_chars.append(chr(byte_val))
            else:
                ascii_chars.append('.')
    
    ascii_text = ''.join(ascii_chars)
    # Look for G-code in ASCII representation
    for line in ascii_text.split('\n'):
        line = line.strip()
        if re.search(r'^[GM]\d+', line) or (re.search(r'[GM]\d+', line) and len(line) > 5):
            gcode_patterns.append(line)
    
    return gcode_patterns

def extract_from_pcap(pcap_file):
    """Extract G-code from a pcapng file"""
    print(f"\n{'='*80}")
    print(f"EXTRACTING G-CODE FROM: {pcap_file}")
    print(f"{'='*80}\n")
    
    packets = rdpcap(pcap_file)
    all_gcode = []
    request_num = 0
    
    for packet in packets:
        if packet.haslayer(IP) and packet.haslayer(TCP):
            if packet.haslayer(Raw):
                raw_data = packet[Raw].load
                
                # Check if this looks like HTTP POST data
                try:
                    http_str = raw_data.decode('utf-8', errors='ignore')
                    if http_str.startswith(('POST ', 'GET ')) or 'Content-Type' in http_str or 'multipart' in http_str.lower():
                        # This is HTTP, extract body
                        if '\r\n\r\n' in http_str:
                            body_start = http_str.find('\r\n\r\n') + 4
                            body = http_str[body_start:]
                            
                            # Try to decode base64 body
                            body_clean = body.strip().replace('\n', '').replace('\r', '')
                            if body_clean and not body_clean.startswith('--'):
                                try:
                                    decoded = base64.b64decode(body_clean)
                                    request_num += 1
                                    print(f"--- Request #{request_num} ---")
                                    print(f"Source: {packet[IP].src}:{packet[TCP].sport}")
                                    print(f"Destination: {packet[IP].dst}:{packet[TCP].dport}")
                                    print(f"Body length: {len(decoded)} bytes")
                                    
                                    # Extract G-code
                                    gcode = extract_gcode_from_payload(decoded)
                                    if gcode:
                                        print(f"\nG-CODE FOUND ({len(gcode)} lines):")
                                        print("-" * 80)
                                        for line in gcode[:100]:  # Limit to first 100 lines
                                            print(line)
                                        if len(gcode) > 100:
                                            print(f"... ({len(gcode) - 100} more lines)")
                                        all_gcode.extend(gcode)
                                    else:
                                        # Show first 200 bytes as hex to help debug
                                        print(f"\nNo G-code found. First 200 bytes (hex):")
                                        print(decoded[:200].hex())
                                        print(f"\nFirst 200 bytes (ASCII):")
                                        ascii_repr = ''.join(chr(b) if 32 <= b <= 126 else '.' for b in decoded[:200])
                                        print(ascii_repr)
                                    print()
                                except:
                                    # Not base64, try direct extraction
                                    request_num += 1
                                    print(f"--- Request #{request_num} (non-base64) ---")
                                    print(f"Source: {packet[IP].src}:{packet[TCP].sport}")
                                    print(f"Destination: {packet[IP].dst}:{packet[TCP].dport}")
                                    
                                    gcode = extract_gcode_from_payload(raw_data)
                                    if gcode:
                                        print(f"\nG-CODE FOUND ({len(gcode)} lines):")
                                        for line in gcode[:100]:
                                            print(line)
                                        all_gcode.extend(gcode)
                                    print()
                except:
                    # Try direct extraction from raw data
                    gcode = extract_gcode_from_payload(raw_data)
                    if gcode:
                        request_num += 1
                        print(f"--- Request #{request_num} (raw data) ---")
                        print(f"Source: {packet[IP].src}:{packet[TCP].sport}")
                        print(f"Destination: {packet[IP].dst}:{packet[TCP].dport}")
                        print(f"\nG-CODE FOUND ({len(gcode)} lines):")
                        for line in gcode[:100]:
                            print(line)
                        all_gcode.extend(gcode)
                        print()
    
    return all_gcode

def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    
    files_to_process = ['test1.pcapng', 'test2.pcapng']
    all_gcode_files = {}
    
    for pcap_file in files_to_process:
        if os.path.exists(pcap_file):
            gcode = extract_from_pcap(pcap_file)
            all_gcode_files[pcap_file] = gcode
            
            # Save G-code to file
            if gcode:
                output_file = pcap_file.replace('.pcapng', '_gcode.txt')
                with open(output_file, 'w', encoding='utf-8') as f:
                    f.write(f"G-CODE EXTRACTED FROM: {pcap_file}\n")
                    f.write("="*80 + "\n\n")
                    for line in gcode:
                        f.write(line + "\n")
                print(f"\n[OK] G-code saved to: {output_file}")
                print(f"  Total G-code lines: {len(gcode)}\n")
            else:
                print(f"\n[NO] No G-code found in {pcap_file}\n")
        else:
            print(f"File not found: {pcap_file}")
    
    # Create combined G-code file
    if any(all_gcode_files.values()):
        with open('combined_gcode.txt', 'w', encoding='utf-8') as f:
            f.write("COMBINED G-CODE FROM ALL FILES\n")
            f.write("="*80 + "\n\n")
            for pcap_file, gcode in all_gcode_files.items():
                if gcode:
                    f.write(f"\n--- From {pcap_file} ---\n")
                    for line in gcode:
                        f.write(line + "\n")
        print("✓ Combined G-code saved to: combined_gcode.txt")

if __name__ == '__main__':
    main()
