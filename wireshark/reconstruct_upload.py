#!/usr/bin/env python3
"""
Script to reconstruct the full upload request and check for requirements
"""
import os
from scapy.all import rdpcap, IP, TCP, Raw
import re

def reconstruct_upload_request(pcap_file):
    """Reconstruct the complete upload request body"""
    print(f"\n{'='*80}")
    print(f"RECONSTRUCTING UPLOAD REQUEST: {pcap_file}")
    print(f"{'='*80}\n")
    
    packets = rdpcap(pcap_file)
    upload_data = {}
    
    # Find all packets related to upload
    for i, packet in enumerate(packets):
        if packet.haslayer(IP) and packet.haslayer(TCP) and packet.haslayer(Raw):
            raw_data = packet[Raw].load
            try:
                http_str = raw_data.decode('utf-8', errors='ignore')
                
                # Check if it's an upload request
                if '/upload' in http_str and 'POST' in http_str:
                    src = packet[IP].src
                    dst = packet[IP].dst
                    sport = packet[TCP].sport
                    dport = packet[TCP].dport
                    timestamp = float(packet.time)
                    
                    # Extract headers
                    headers = {}
                    if '\r\n\r\n' in http_str:
                        header_part, body_part = http_str.split('\r\n\r\n', 1)
                    elif '\n\n' in http_str:
                        header_part, body_part = http_str.split('\n\n', 1)
                    else:
                        header_part = http_str
                        body_part = ''
                    
                    for line in header_part.split('\n'):
                        if ':' in line:
                            key, value = line.split(':', 1)
                            headers[key.strip()] = value.strip()
                    
                    # Store upload request info
                    conn_key = f"{src}:{sport}->{dst}:{dport}"
                    if conn_key not in upload_data:
                        upload_data[conn_key] = {
                            'headers': headers,
                            'body_parts': [],
                            'packets': [],
                            'timestamp': timestamp
                        }
                    
                    upload_data[conn_key]['body_parts'].append(body_part.encode('utf-8', errors='ignore'))
                    upload_data[conn_key]['packets'].append(i + 1)
                
                # Also check for continuation packets (same connection, no HTTP header)
                elif packet.haslayer(TCP):
                    src = packet[IP].src
                    dst = packet[IP].dst
                    sport = packet[TCP].sport
                    dport = packet[TCP].dport
                    conn_key = f"{src}:{sport}->{dst}:{dport}"
                    reverse_key = f"{dst}:{dport}->{src}:{sport}"
                    
                    # Check if this might be a continuation of upload
                    if conn_key in upload_data or reverse_key in upload_data:
                        # This could be continuation data
                        try:
                            # Try to decode as text (might be G-code)
                            text_data = raw_data.decode('utf-8', errors='ignore')
                            if any(cmd in text_data for cmd in ['G21', 'G90', 'G0', 'G1', 'M']):
                                if conn_key in upload_data:
                                    upload_data[conn_key]['body_parts'].append(raw_data)
                                elif reverse_key in upload_data:
                                    upload_data[reverse_key]['body_parts'].append(raw_data)
                        except:
                            if conn_key in upload_data:
                                upload_data[conn_key]['body_parts'].append(raw_data)
                            elif reverse_key in upload_data:
                                upload_data[reverse_key]['body_parts'].append(raw_data)
            except:
                pass
    
    # Reconstruct and analyze
    for conn_key, data in upload_data.items():
        print(f"Connection: {conn_key}")
        print(f"Packets: {data['packets']}")
        print(f"Timestamp: {data['timestamp']:.6f}")
        print(f"\nHeaders:")
        for key, value in data['headers'].items():
            print(f"  {key}: {value}")
        
        # Reconstruct full body
        full_body = b''.join(data['body_parts'])
        print(f"\nFull body length: {len(full_body)} bytes")
        print(f"Content-Length header: {data['headers'].get('Content-Length', 'N/A')}")
        
        # Parse multipart data
        try:
            body_str = full_body.decode('utf-8', errors='ignore')
            print(f"\nFull body content:")
            print("-" * 80)
            
            # Extract boundary
            content_type = data['headers'].get('Content-Type', '')
            boundary_match = re.search(r'boundary=([^\s;]+)', content_type)
            if boundary_match:
                boundary = boundary_match.group(1)
                print(f"Boundary: {boundary}")
                
                # Split by boundary
                parts = body_str.split(f'--{boundary}')
                print(f"\nMultipart parts: {len(parts)}")
                
                for i, part in enumerate(parts):
                    if not part.strip() or part.strip() == '--':
                        continue
                    
                    print(f"\n--- Part {i} ---")
                    # Extract headers and content
                    if '\r\n\r\n' in part:
                        part_headers, part_content = part.split('\r\n\r\n', 1)
                    elif '\n\n' in part:
                        part_headers, part_content = part.split('\n\n', 1)
                    else:
                        part_headers = ''
                        part_content = part
                    
                    print(f"Headers: {part_headers[:200]}")
                    
                    # Check for G-code
                    if 'name="clear"' in part_headers or 'filename' in part_headers.lower():
                        print(f"Content (first 500 chars):")
                        print(part_content[:500])
                        
                        # Extract G-code lines
                        gcode_lines = []
                        for line in part_content.split('\n'):
                            line = line.strip()
                            if re.match(r'^[GM]\d+', line):
                                gcode_lines.append(line)
                        
                        if gcode_lines:
                            print(f"\nG-code lines found: {len(gcode_lines)}")
                            print("First 10 G-code lines:")
                            for line in gcode_lines[:10]:
                                print(f"  {line}")
        except Exception as e:
            print(f"Error parsing body: {e}")
            print(f"Body (hex, first 200 bytes): {full_body[:200].hex()}")
        
        print("\n" + "="*80 + "\n")
    
    return upload_data

def check_requirements(upload_data):
    """Check what's required to send the upload"""
    print("\nREQUIREMENTS ANALYSIS:")
    print("="*80)
    
    requirements = {
        'authentication': False,
        'session_cookie': False,
        'token': False,
        'sequence_numbers': False,
        'special_headers': [],
        'pre_requests': []
    }
    
    for conn_key, data in upload_data.items():
        headers = data['headers']
        
        # Check for authentication
        if 'Cookie' in headers or 'Authorization' in headers:
            requirements['authentication'] = True
            if 'Cookie' in headers:
                requirements['session_cookie'] = True
            if 'Authorization' in headers or 'token' in str(headers).lower():
                requirements['token'] = True
        
        # Check for special headers
        special_headers = ['X-Request-ID', 'X-Sequence', 'X-Transaction-ID', 'X-Request-Number']
        for header in special_headers:
            if header in headers:
                requirements['special_headers'].append(header)
                requirements['sequence_numbers'] = True
        
        # Check Content-Type
        if 'Content-Type' in headers:
            requirements['special_headers'].append('Content-Type')
    
    print(f"Authentication required: {requirements['authentication']}")
    print(f"Session cookie required: {requirements['session_cookie']}")
    print(f"Token required: {requirements['token']}")
    print(f"Sequence numbers found: {requirements['sequence_numbers']}")
    print(f"Special headers: {requirements['special_headers']}")
    
    return requirements

def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    
    files_to_analyze = ['test1.pcapng', 'test2.pcapng']
    
    all_requirements = {}
    
    for pcap_file in files_to_analyze:
        if os.path.exists(pcap_file):
            upload_data = reconstruct_upload_request(pcap_file)
            requirements = check_requirements(upload_data)
            all_requirements[pcap_file] = requirements
    
    # Summary
    print("\n\n" + "="*80)
    print("SUMMARY - CAN YOU SEND G-CODE DIRECTLY?")
    print("="*80)
    
    for pcap_file, req in all_requirements.items():
        print(f"\n{pcap_file}:")
        if not req['authentication'] and not req['session_cookie'] and not req['token']:
            print("  [OK] NO AUTHENTICATION REQUIRED - You can send G-code directly!")
        else:
            print("  [NO] Authentication/Session required - Need to establish session first")
        
        if req['sequence_numbers']:
            print("  [NO] Sequence numbers found - Must maintain sequence")
        else:
            print("  [OK] NO SEQUENCE NUMBERS - Can send independently")
        
        if req['special_headers']:
            print(f"  Required headers: {', '.join(req['special_headers'])}")

if __name__ == '__main__':
    main()
