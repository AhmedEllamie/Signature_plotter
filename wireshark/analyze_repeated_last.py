#!/usr/bin/env python3
"""
Analyze test1_repeatedthelast.pcapng to find the trigger command
"""
import os
from scapy.all import rdpcap, IP, TCP, Raw
import re

def analyze_repeated_last(pcap_file):
    """Analyze the repeated last capture to find execution trigger"""
    print(f"\n{'='*80}")
    print(f"ANALYZING: {pcap_file}")
    print(f"Looking for trigger command to print last uploaded G-code...")
    print(f"{'='*80}\n")
    
    packets = rdpcap(pcap_file)
    all_requests = []
    all_responses = []
    
    for i, packet in enumerate(packets):
        if packet.haslayer(IP) and packet.haslayer(TCP) and packet.haslayer(Raw):
            raw_data = packet[Raw].load
            try:
                http_str = raw_data.decode('utf-8', errors='ignore')
                timestamp = float(packet.time)
                src = packet[IP].src
                dst = packet[IP].dst
                sport = packet[TCP].sport
                dport = packet[TCP].dport
                
                # Check for HTTP request
                if http_str.startswith(('GET ', 'POST ', 'PUT ', 'DELETE ', 'PATCH ', 'HEAD ', 'OPTIONS ')):
                    first_line = http_str.split('\n')[0] if '\n' in http_str else http_str.split('\r\n')[0]
                    parts = first_line.split(' ')
                    method = parts[0]
                    path = parts[1] if len(parts) > 1 else ''
                    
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
                    
                    request_info = {
                        'packet': i + 1,
                        'timestamp': timestamp,
                        'src': src,
                        'dst': dst,
                        'sport': sport,
                        'dport': dport,
                        'method': method,
                        'path': path,
                        'headers': headers,
                        'body': body
                    }
                    
                    all_requests.append(request_info)
                    
                    print(f"[Packet #{i+1}] {method} {path}")
                    print(f"  Time: {timestamp:.6f}")
                    print(f"  From: {src}:{sport} -> {dst}:{dport}")
                    
                    # Check if this looks like a trigger
                    path_lower = path.lower()
                    trigger_keywords = ['start', 'print', 'execute', 'run', 'play', 'begin', 'go', 'trigger', 'repeat', 'last', 'resume']
                    found_keywords = [kw for kw in trigger_keywords if kw in path_lower]
                    if found_keywords:
                        print(f"  *** POTENTIAL TRIGGER! Contains: {found_keywords} ***")
                    
                    # Show key headers
                    important_headers = ['Host', 'Content-Type', 'Cookie', 'Authorization', 'X-', 'User-Agent']
                    print(f"  Headers:")
                    for key, value in headers.items():
                        if any(imp in key for imp in important_headers):
                            print(f"    {key}: {value[:100]}")
                    
                    # Show body if present and interesting
                    if body:
                        body_preview = body[:300].replace('\n', ' ').replace('\r', ' ')
                        print(f"  Body preview: {body_preview}...")
                        
                        # Check for G-code in body
                        if re.search(r'^[GM]\d+', body, re.MULTILINE):
                            print(f"  *** Contains G-code commands! ***")
                    
                    print()
                
                # Check for HTTP response
                elif http_str.startswith('HTTP/'):
                    status_parts = http_str.split(' ')
                    status_code = status_parts[1] if len(status_parts) > 1 else 'UNKNOWN'
                    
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
                    
                    response_info = {
                        'packet': i + 1,
                        'timestamp': timestamp,
                        'src': src,
                        'dst': dst,
                        'sport': sport,
                        'dport': dport,
                        'status': status_code,
                        'headers': headers,
                        'body': body_part[:500] if body_part else ''
                    }
                    
                    all_responses.append(response_info)
                    
                    print(f"[Packet #{i+1}] HTTP {status_code} Response")
                    print(f"  Time: {timestamp:.6f}")
                    print(f"  From: {src}:{sport} -> {dst}:{dport}")
                    if 'Content-Type' in headers:
                        print(f"  Content-Type: {headers['Content-Type']}")
                    if body_part:
                        print(f"  Body: {body_part[:200]}...")
                    print()
            except Exception as e:
                pass
    
    # Summary
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    
    print(f"\nTotal Requests: {len(all_requests)}")
    print(f"Total Responses: {len(all_responses)}")
    
    # Group by endpoint
    print("\n" + "-"*80)
    print("ALL ENDPOINTS FOUND:")
    print("-"*80)
    
    endpoints = {}
    for req in all_requests:
        endpoint_key = f"{req['dst']}:{req['method']}:{req['path']}"
        if endpoint_key not in endpoints:
            endpoints[endpoint_key] = []
        endpoints[endpoint_key].append(req)
    
    for endpoint_key, requests in sorted(endpoints.items()):
        host, method, path = endpoint_key.split(':', 2)
        print(f"\n{method} {path}")
        print(f"  Host: {host}")
        print(f"  Count: {len(requests)}")
        
        # Check if this is the printer
        if '192.168.48.102' in host:
            print(f"  *** PRINTER ENDPOINT! ***")
        
        # Show first request details
        if requests:
            first = requests[0]
            print(f"  First request at packet #{first['packet']}")
            if first['body']:
                print(f"  Body: {first['body'][:200]}...")
    
    # Check for trigger-like requests
    print("\n" + "-"*80)
    print("TRIGGER-LIKE REQUESTS:")
    print("-"*80)
    
    trigger_requests = []
    for req in all_requests:
        path_lower = req['path'].lower()
        body_lower = req['body'].lower() if req['body'] else ''
        combined = path_lower + ' ' + body_lower
        
        trigger_keywords = ['start', 'print', 'execute', 'run', 'play', 'begin', 'go', 'trigger', 'repeat', 'last', 'resume', 'continue']
        if any(kw in combined for kw in trigger_keywords):
            trigger_requests.append(req)
    
    if trigger_requests:
        print(f"\nFound {len(trigger_requests)} potential trigger request(s):")
        for req in trigger_requests:
            print(f"\n  {req['method']} {req['path']}")
            print(f"  Host: {req['dst']}")
            print(f"  Packet: #{req['packet']}")
            if req['body']:
                print(f"  Body: {req['body'][:300]}...")
    else:
        print("\nNo obvious trigger requests found, but check the endpoints above.")
    
    # Save detailed report
    output_file = pcap_file.replace('.pcapng', '_trigger_analysis.txt')
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(f"TRIGGER ANALYSIS: {pcap_file}\n")
        f.write("="*80 + "\n\n")
        
        f.write("ALL REQUESTS:\n")
        f.write("-"*80 + "\n")
        for req in all_requests:
            f.write(f"\n[{req['packet']}] {req['method']} {req['path']}\n")
            f.write(f"Time: {req['timestamp']:.6f}\n")
            f.write(f"From: {req['src']}:{req['sport']} -> {req['dst']}:{req['dport']}\n")
            f.write("Headers:\n")
            for key, value in req['headers'].items():
                f.write(f"  {key}: {value}\n")
            if req['body']:
                f.write(f"Body: {req['body']}\n")
            f.write("\n")
    
    print(f"\n[OK] Detailed analysis saved to: {output_file}")
    
    return all_requests, all_responses

def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    
    pcap_file = 'test1_repeatedthelast.pcapng'
    if os.path.exists(pcap_file):
        requests, responses = analyze_repeated_last(pcap_file)
    else:
        print(f"File not found: {pcap_file}")

if __name__ == '__main__':
    main()
