#!/usr/bin/env python3
"""
Check all endpoints and see if there's a start/execute/print endpoint
"""
import os
from scapy.all import rdpcap, IP, TCP, Raw
import re

def analyze_all_endpoints(pcap_file):
    """Find all unique endpoints and check for execution triggers"""
    print(f"\n{'='*80}")
    print(f"ANALYZING ALL ENDPOINTS: {pcap_file}")
    print(f"{'='*80}\n")
    
    packets = rdpcap(pcap_file)
    endpoints = {}
    all_requests = []
    
    for i, packet in enumerate(packets):
        if packet.haslayer(IP) and packet.haslayer(TCP) and packet.haslayer(Raw):
            raw_data = packet[Raw].load
            try:
                http_str = raw_data.decode('utf-8', errors='ignore')
                
                if http_str.startswith(('GET ', 'POST ', 'PUT ', 'DELETE ', 'PATCH ')):
                    first_line = http_str.split('\n')[0] if '\n' in http_str else http_str.split('\r\n')[0]
                    parts = first_line.split(' ')
                    if len(parts) >= 2:
                        method = parts[0]
                        path = parts[1].split('?')[0]  # Remove query params
                        
                        src = packet[IP].src
                        dst = packet[IP].dst
                        timestamp = float(packet.time)
                        
                        # Extract headers
                        headers = {}
                        body = ''
                        if '\r\n\r\n' in http_str:
                            header_part, body_part = http_str.split('\r\n\r\n', 1)
                            body = body_part
                        elif '\n\n' in http_str:
                            header_part, body_part = http_str.split('\n\n', 1)
                            body = body_part
                        else:
                            header_part = http_str
                        
                        for line in header_part.split('\n'):
                            if ':' in line:
                                key, value = line.split(':', 1)
                                headers[key.strip()] = value.strip()
                        
                        endpoint_key = f"{dst}:{method}:{path}"
                        
                        if endpoint_key not in endpoints:
                            endpoints[endpoint_key] = {
                                'host': dst,
                                'method': method,
                                'path': path,
                                'count': 0,
                                'requests': []
                            }
                        
                        endpoints[endpoint_key]['count'] += 1
                        endpoints[endpoint_key]['requests'].append({
                            'packet': i + 1,
                            'timestamp': timestamp,
                            'src': src,
                            'headers': headers,
                            'body': body[:500] if body else ''
                        })
                        
                        all_requests.append({
                            'packet': i + 1,
                            'timestamp': timestamp,
                            'method': method,
                            'path': path,
                            'host': dst,
                            'src': src,
                            'headers': headers,
                            'body': body[:500] if body else ''
                        })
            except:
                pass
    
    # Print all unique endpoints
    print("ALL UNIQUE ENDPOINTS FOUND:")
    print("-" * 80)
    
    # Sort by host, then path
    sorted_endpoints = sorted(endpoints.items(), key=lambda x: (x[1]['host'], x[1]['path']))
    
    for endpoint_key, endpoint_info in sorted_endpoints:
        print(f"\n{endpoint_info['method']} {endpoint_info['path']}")
        print(f"  Host: {endpoint_info['host']}")
        print(f"  Count: {endpoint_info['count']} request(s)")
        
        # Check if this looks like an execution trigger
        path_lower = endpoint_info['path'].lower()
        trigger_keywords = ['start', 'print', 'execute', 'run', 'play', 'begin', 'go', 'trigger']
        if any(keyword in path_lower for keyword in trigger_keywords):
            print(f"  *** POTENTIAL EXECUTION TRIGGER! ***")
            print(f"  Contains trigger keywords: {[kw for kw in trigger_keywords if kw in path_lower]}")
        
        # Show first request details
        if endpoint_info['requests']:
            first_req = endpoint_info['requests'][0]
            print(f"  First request at packet #{first_req['packet']}, time: {first_req['timestamp']:.6f}")
            if first_req['body']:
                print(f"  Body preview: {first_req['body'][:200]}...")
    
    # Check for upload endpoint and see what happens around it
    print("\n" + "="*80)
    print("UPLOAD ENDPOINT ANALYSIS:")
    print("="*80)
    
    upload_requests = [r for r in all_requests if '/upload' in r['path']]
    if upload_requests:
        for upload_req in upload_requests:
            print(f"\nUpload request at packet #{upload_req['packet']}, time: {upload_req['timestamp']:.6f}")
            
            # Find requests before and after
            before_requests = [r for r in all_requests if r['timestamp'] < upload_req['timestamp'] and r['host'] == upload_req['host']]
            after_requests = [r for r in all_requests if r['timestamp'] > upload_req['timestamp'] and r['host'] == upload_req['host']]
            
            print(f"  Requests to same host BEFORE upload: {len(before_requests)}")
            for req in before_requests[-5:]:  # Last 5 before
                time_diff = upload_req['timestamp'] - req['timestamp']
                print(f"    -{time_diff:.3f}s: {req['method']} {req['path']}")
            
            print(f"  Requests to same host AFTER upload: {len(after_requests)}")
            for req in after_requests[:5]:  # First 5 after
                time_diff = req['timestamp'] - upload_req['timestamp']
                print(f"    +{time_diff:.3f}s: {req['method']} {req['path']}")
                if any(kw in req['path'].lower() for kw in ['start', 'print', 'execute', 'run']):
                    print(f"      *** POTENTIAL TRIGGER! ***")
    
    # Check for G-code in request bodies
    print("\n" + "="*80)
    print("REQUESTS WITH G-CODE IN BODY:")
    print("="*80)
    
    gcode_requests = []
    for req in all_requests:
        if req['body']:
            # Check if body contains G-code
            if re.search(r'^[GM]\d+', req['body'], re.MULTILINE):
                gcode_requests.append(req)
    
    if gcode_requests:
        print(f"Found {len(gcode_requests)} requests with G-code:")
        for req in gcode_requests:
            print(f"\n  {req['method']} {req['path']}")
            print(f"  Host: {req['host']}")
            print(f"  Packet: #{req['packet']}")
            print(f"  Time: {req['timestamp']:.6f}")
            print(f"  Body preview: {req['body'][:300]}...")
    else:
        print("No requests with G-code in body found (G-code only in upload multipart)")
    
    # Save detailed report
    output_file = pcap_file.replace('.pcapng', '_all_endpoints.txt')
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(f"ALL ENDPOINTS ANALYSIS: {pcap_file}\n")
        f.write("="*80 + "\n\n")
        
        f.write("UNIQUE ENDPOINTS:\n")
        f.write("-"*80 + "\n")
        for endpoint_key, endpoint_info in sorted_endpoints:
            f.write(f"\n{endpoint_info['method']} {endpoint_info['path']}\n")
            f.write(f"Host: {endpoint_info['host']}\n")
            f.write(f"Count: {endpoint_info['count']}\n")
            f.write("Requests:\n")
            for req in endpoint_info['requests']:
                f.write(f"  Packet #{req['packet']}, Time: {req['timestamp']:.6f}\n")
                f.write(f"  From: {req['src']}\n")
                if req['body']:
                    f.write(f"  Body: {req['body'][:500]}\n")
                f.write("\n")
    
    print(f"\n[OK] Detailed report saved to: {output_file}")
    
    return endpoints, all_requests

def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    
    files_to_analyze = ['test1.pcapng', 'test2.pcapng']
    
    for pcap_file in files_to_analyze:
        if os.path.exists(pcap_file):
            endpoints, requests = analyze_all_endpoints(pcap_file)

if __name__ == '__main__':
    main()
