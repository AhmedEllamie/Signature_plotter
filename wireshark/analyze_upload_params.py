#!/usr/bin/env python3
"""
Analyze upload request parameters to see if there's an execution flag
"""
import os
from scapy.all import rdpcap, IP, TCP, Raw
import re

def analyze_upload_parameters(pcap_file):
    """Analyze the upload request in detail"""
    print(f"\n{'='*80}")
    print(f"ANALYZING UPLOAD PARAMETERS: {pcap_file}")
    print(f"{'='*80}\n")
    
    packets = rdpcap(pcap_file)
    
    for i, packet in enumerate(packets):
        if packet.haslayer(IP) and packet.haslayer(TCP) and packet.haslayer(Raw):
            raw_data = packet[Raw].load
            try:
                http_str = raw_data.decode('utf-8', errors='ignore')
                
                if '/upload' in http_str and 'POST' in http_str:
                    print(f"Found upload request at packet #{i+1}\n")
                    
                    # Extract full request
                    if '\r\n\r\n' in http_str:
                        header_part, body_part = http_str.split('\r\n\r\n', 1)
                    elif '\n\n' in http_str:
                        header_part, body_part = http_str.split('\n\n', 1)
                    else:
                        header_part = http_str
                        body_part = ''
                    
                    # Parse headers
                    headers = {}
                    for line in header_part.split('\n'):
                        if ':' in line:
                            key, value = line.split(':', 1)
                            headers[key.strip()] = value.strip()
                    
                    print("HTTP HEADERS:")
                    print("-" * 80)
                    for key, value in headers.items():
                        print(f"  {key}: {value}")
                    
                    # Check URL for query parameters
                    first_line = header_part.split('\n')[0]
                    if '?' in first_line:
                        query_part = first_line.split('?')[1].split(' ')[0]
                        print(f"\nQUERY PARAMETERS: {query_part}")
                    else:
                        print("\nQUERY PARAMETERS: None")
                    
                    # Parse multipart body
                    print("\nMULTIPART BODY ANALYSIS:")
                    print("-" * 80)
                    
                    content_type = headers.get('Content-Type', '')
                    boundary_match = re.search(r'boundary=([^\s;]+)', content_type)
                    
                    if boundary_match:
                        boundary = boundary_match.group(1)
                        print(f"Boundary: {boundary}\n")
                        
                        # Split by boundary
                        parts = body_part.split(f'--{boundary}')
                        
                        for part_idx, part in enumerate(parts):
                            if not part.strip() or part.strip() == '--':
                                continue
                            
                            print(f"--- Part {part_idx} ---")
                            
                            # Extract headers and content
                            if '\r\n\r\n' in part:
                                part_headers, part_content = part.split('\r\n\r\n', 1)
                            elif '\n\n' in part:
                                part_headers, part_content = part.split('\n\n', 1)
                            else:
                                part_headers = part
                                part_content = ''
                            
                            # Parse part headers
                            part_header_dict = {}
                            for line in part_headers.split('\n'):
                                line = line.strip()
                                if ':' in line:
                                    key, value = line.split(':', 1)
                                    part_header_dict[key.strip()] = value.strip()
                            
                            print("Part Headers:")
                            for key, value in part_header_dict.items():
                                print(f"  {key}: {value}")
                            
                            # Check for name parameter
                            if 'Content-Disposition' in part_header_dict:
                                disp = part_header_dict['Content-Disposition']
                                # Extract name
                                name_match = re.search(r'name="([^"]+)"', disp)
                                if name_match:
                                    name = name_match.group(1)
                                    print(f"\n  Field Name: {name}")
                                
                                # Extract filename
                                filename_match = re.search(r'filename="([^"]+)"', disp)
                                if filename_match:
                                    filename = filename_match.group(1)
                                    print(f"  Filename: {filename}")
                                    
                                    # Check if filename has meaning
                                    if filename.startswith('/'):
                                        print(f"    Note: Filename starts with '/' - might be a path or ID")
                            
                            # Show content
                            content_preview = part_content.strip()[:200]
                            print(f"\n  Content preview: {content_preview}")
                            
                            # Check if content looks like a command or flag
                            if part_content.strip() in ['/', '1', '0', 'true', 'false', 'start', 'execute']:
                                print(f"    *** POTENTIAL EXECUTION FLAG! Value: '{part_content.strip()}'")
                            
                            print()
                    
                    # Check if there are any execution-related keywords
                    print("\nEXECUTION KEYWORDS CHECK:")
                    print("-" * 80)
                    execution_keywords = ['start', 'execute', 'run', 'print', 'play', 'go', 'begin', 'trigger', 'auto']
                    found_keywords = []
                    
                    full_request = http_str.lower()
                    for keyword in execution_keywords:
                        if keyword in full_request:
                            found_keywords.append(keyword)
                            # Find context
                            idx = full_request.find(keyword)
                            context = http_str[max(0, idx-50):min(len(http_str), idx+50)]
                            print(f"  Found '{keyword}' in request")
                            print(f"    Context: ...{context}...")
                    
                    if not found_keywords:
                        print("  No execution keywords found in request")
                    
                    print("\n" + "="*80)
                    print("ANALYSIS:")
                    print("="*80)
                    print("\nThe upload request contains:")
                    print("  1. 'clear' parameter = '/'")
                    print("  2. 'path' parameter (may be empty)")
                    print("  3. 'myfile[]' with G-code content")
                    print("\nPossible interpretations:")
                    print("  - 'clear' = '/' might mean 'clear and execute' or 'root path'")
                    print("  - The printer might auto-execute uploaded G-code")
                    print("  - The printer might queue it and wait for manual start")
                    print("  - There might be a separate API endpoint not captured")
                    print("\nRecommendation: Try different 'clear' values or check printer documentation")
                    
                    return
            except Exception as e:
                print(f"Error: {e}")
                import traceback
                traceback.print_exc()

def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    
    files_to_analyze = ['test1.pcapng', 'test2.pcapng']
    
    for pcap_file in files_to_analyze:
        if os.path.exists(pcap_file):
            analyze_upload_parameters(pcap_file)
            print()

if __name__ == '__main__':
    main()
