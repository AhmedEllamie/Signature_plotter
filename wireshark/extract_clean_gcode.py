#!/usr/bin/env python3
"""
Script to extract clean G-code from pcapng files, properly parsing multipart form data
"""
import base64
import re
import os
from scapy.all import rdpcap, IP, TCP, Raw

def extract_gcode_from_text(text):
    """Extract G-code lines from text"""
    gcode_lines = []
    for line in text.split('\n'):
        line = line.strip()
        # Match G-code patterns: G0, G1, G28, M104, M140, etc.
        if re.match(r'^[GM]\d+', line) or (re.search(r'[GM]\d+', line) and any(c in line for c in ['X', 'Y', 'Z', 'E', 'F'])):
            # Clean up the line - remove extra dots or formatting
            line = re.sub(r'\.{2,}', '', line)  # Remove multiple dots
            if line and len(line) > 2:
                gcode_lines.append(line)
    return gcode_lines

def parse_multipart_form_data(data):
    """Parse multipart form data to extract file content"""
    try:
        text = data.decode('utf-8', errors='ignore')
        
        # Look for multipart boundary
        if 'Content-Disposition: form-data' in text:
            # Try to find the actual G-code content
            # G-code usually comes after headers in multipart
            lines = text.split('\n')
            in_gcode_section = False
            gcode_lines = []
            
            for line in lines:
                line = line.strip()
                # Skip empty lines and headers
                if not line or line.startswith('Content-') or line.startswith('--') or 'multipart' in line.lower():
                    if 'filename' in line.lower() or 'Content-Type' in line:
                        in_gcode_section = True
                    continue
                
                if in_gcode_section:
                    # Check if this looks like G-code
                    if re.match(r'^[GM]\d+', line):
                        gcode_lines.append(line)
                    elif gcode_lines:  # If we've started collecting G-code
                        if re.search(r'[GM]\d+', line) and any(c in line for c in ['X', 'Y', 'Z', 'E', 'F']):
                            gcode_lines.append(line)
                        elif line and not line.startswith('--'):
                            # Might be continuation
                            gcode_lines.append(line)
            
            if gcode_lines:
                return gcode_lines
        
        # Try direct extraction
        return extract_gcode_from_text(text)
    except:
        return []

def extract_from_pcap(pcap_file):
    """Extract G-code from a pcapng file"""
    print(f"\n{'='*80}")
    print(f"EXTRACTING G-CODE FROM: {pcap_file}")
    print(f"{'='*80}\n")
    
    packets = rdpcap(pcap_file)
    all_gcode = []
    request_num = 0
    
    for packet in packets:
        if packet.haslayer(IP) and packet.haslayer(TCP) and packet.haslayer(Raw):
            raw_data = packet[Raw].load
            
            # Check if this is an HTTP POST request
            try:
                http_str = raw_data.decode('utf-8', errors='ignore')
                
                # Check for upload endpoint
                if '/upload' in http_str or 'multipart/form-data' in http_str.lower():
                    request_num += 1
                    print(f"--- Request #{request_num} (Upload) ---")
                    print(f"Source: {packet[IP].src}:{packet[TCP].sport}")
                    print(f"Destination: {packet[IP].dst}:{packet[TCP].dport}")
                    
                    # Extract G-code from multipart data
                    gcode = parse_multipart_form_data(raw_data)
                    
                    if gcode:
                        print(f"\nG-CODE FOUND ({len(gcode)} lines):")
                        print("-" * 80)
                        for line in gcode:
                            print(line)
                        all_gcode.extend(gcode)
                        print()
                    else:
                        # Try to find G-code in the raw data
                        gcode = extract_gcode_from_text(http_str)
                        if gcode:
                            print(f"\nG-CODE FOUND IN RAW DATA ({len(gcode)} lines):")
                            print("-" * 80)
                            for line in gcode[:50]:  # Show first 50
                                print(line)
                            if len(gcode) > 50:
                                print(f"... ({len(gcode) - 50} more lines)")
                            all_gcode.extend(gcode)
                            print()
            except:
                # Try direct extraction
                gcode = extract_gcode_from_text(raw_data.decode('utf-8', errors='ignore'))
                if gcode:
                    request_num += 1
                    print(f"--- Request #{request_num} ---")
                    print(f"Source: {packet[IP].src}:{packet[TCP].sport}")
                    print(f"Destination: {packet[IP].dst}:{packet[TCP].dport}")
                    print(f"\nG-CODE FOUND ({len(gcode)} lines):")
                    for line in gcode[:50]:
                        print(line)
                    if len(gcode) > 50:
                        print(f"... ({len(gcode) - 50} more lines)")
                    all_gcode.extend(gcode)
                    print()
    
    # Remove duplicates while preserving order
    seen = set()
    unique_gcode = []
    for line in all_gcode:
        if line not in seen:
            seen.add(line)
            unique_gcode.append(line)
    
    return unique_gcode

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
                    f.write("-" * 80 + "\n")
                    for line in gcode:
                        f.write(line + "\n")
                    f.write("\n")
        print("[OK] Combined G-code saved to: combined_gcode.txt")

if __name__ == '__main__':
    main()
