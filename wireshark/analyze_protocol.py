#!/usr/bin/env python3
"""
Script to analyze the communication protocol, headers, authentication, and sequence
"""
import os
from scapy.all import rdpcap, IP, TCP, Raw
import re

def analyze_packet_sequence(pcap_file):
    """Analyze packet sequence and communication flow"""
    print(f"\n{'='*80}")
    print(f"ANALYZING PROTOCOL: {pcap_file}")
    print(f"{'='*80}\n")
    
    packets = rdpcap(pcap_file)
    http_requests = []
    http_responses = []
    
    for i, packet in enumerate(packets):
        if packet.haslayer(IP) and packet.haslayer(TCP) and packet.haslayer(Raw):
            raw_data = packet[Raw].load
            try:
                http_str = raw_data.decode('utf-8', errors='ignore')
                
                # Check if it's an HTTP request
                if http_str.startswith(('GET ', 'POST ', 'PUT ', 'DELETE ')):
                    src = packet[IP].src
                    dst = packet[IP].dst
                    sport = packet[TCP].sport
                    dport = packet[TCP].dport
                    timestamp = float(packet.time)
                    
                    # Extract method and path
                    first_line = http_str.split('\n')[0] if '\n' in http_str else http_str.split('\r\n')[0]
                    method_path = first_line.split(' ')[:2] if ' ' in first_line else ['UNKNOWN', '']
                    
                    # Extract headers
                    headers = {}
                    body = b''
                    
                    if '\r\n\r\n' in http_str:
                        header_part, body_part = http_str.split('\r\n\r\n', 1)
                        body = body_part.encode('utf-8', errors='ignore')
                    elif '\n\n' in http_str:
                        header_part, body_part = http_str.split('\n\n', 1)
                        body = body_part.encode('utf-8', errors='ignore')
                    else:
                        header_part = http_str
                    
                    for line in header_part.split('\n'):
                        if ':' in line:
                            key, value = line.split(':', 1)
                            headers[key.strip()] = value.strip()
                    
                    http_requests.append({
                        'packet_num': i + 1,
                        'timestamp': timestamp,
                        'src': src,
                        'dst': dst,
                        'sport': sport,
                        'dport': dport,
                        'method': method_path[0],
                        'path': method_path[1] if len(method_path) > 1 else '',
                        'headers': headers,
                        'body': body,
                        'raw': http_str
                    })
                
                # Check if it's an HTTP response
                elif http_str.startswith('HTTP/'):
                    src = packet[IP].src
                    dst = packet[IP].dst
                    sport = packet[TCP].sport
                    dport = packet[TCP].dport
                    timestamp = float(packet.time)
                    
                    # Extract status
                    first_line = http_str.split('\n')[0] if '\n' in http_str else http_str.split('\r\n')[0]
                    status_parts = first_line.split(' ')
                    status_code = status_parts[1] if len(status_parts) > 1 else 'UNKNOWN'
                    
                    # Extract headers
                    headers = {}
                    if '\r\n\r\n' in http_str:
                        header_part = http_str.split('\r\n\r\n')[0]
                    elif '\n\n' in http_str:
                        header_part = http_str.split('\n\n')[0]
                    else:
                        header_part = http_str
                    
                    for line in header_part.split('\n'):
                        if ':' in line:
                            key, value = line.split(':', 1)
                            headers[key.strip()] = value.strip()
                    
                    http_responses.append({
                        'packet_num': i + 1,
                        'timestamp': timestamp,
                        'src': src,
                        'dst': dst,
                        'sport': sport,
                        'dport': dport,
                        'status': status_code,
                        'headers': headers
                    })
            except:
                pass
    
    # Sort by timestamp
    http_requests.sort(key=lambda x: x['timestamp'])
    http_responses.sort(key=lambda x: x['timestamp'])
    
    # Print request sequence
    print("REQUEST SEQUENCE:")
    print("-" * 80)
    for req in http_requests:
        print(f"\n[Packet #{req['packet_num']}] {req['method']} {req['path']}")
        print(f"  Time: {req['timestamp']:.6f}")
        print(f"  From: {req['src']}:{req['sport']} -> {req['dst']}:{req['dport']}")
        print(f"  Headers:")
        for key, value in req['headers'].items():
            if key.lower() in ['cookie', 'authorization', 'token', 'session', 'content-type', 'content-length', 'host', 'user-agent']:
                print(f"    {key}: {value}")
        
        # Check for important authentication/session data
        if 'Cookie' in req['headers']:
            print(f"  [AUTH] Cookie found: {req['headers']['Cookie'][:100]}...")
        if 'token' in req['headers']:
            print(f"  [AUTH] Token header found: {req['headers']['token'][:100]}...")
        if 'Authorization' in req['headers']:
            print(f"  [AUTH] Authorization header found")
        
        # Check body for tokens
        if req['body']:
            body_str = req['body'].decode('utf-8', errors='ignore')
            if 'token' in body_str.lower():
                # Try to extract token
                token_match = re.search(r'token["\']?\s*[:=]\s*["\']?([^"\'\s,}]+)', body_str, re.IGNORECASE)
                if token_match:
                    print(f"  [AUTH] Token in body: {token_match.group(1)[:50]}...")
    
    # Print response sequence
    print("\n\nRESPONSE SEQUENCE:")
    print("-" * 80)
    for resp in http_responses:
        print(f"\n[Packet #{resp['packet_num']}] HTTP {resp['status']}")
        print(f"  Time: {resp['timestamp']:.6f}")
        print(f"  From: {resp['src']}:{resp['sport']} -> {resp['dst']}:{resp['dport']}")
        if 'Set-Cookie' in resp['headers']:
            print(f"  [SESSION] Set-Cookie: {resp['headers']['Set-Cookie'][:100]}...")
        if 'Content-Type' in resp['headers']:
            print(f"  Content-Type: {resp['headers']['Content-Type']}")
    
    # Analyze communication flow
    print("\n\nCOMMUNICATION FLOW ANALYSIS:")
    print("-" * 80)
    
    # Find upload requests
    upload_requests = [r for r in http_requests if '/upload' in r['path']]
    if upload_requests:
        print(f"\nFound {len(upload_requests)} upload request(s):")
        for req in upload_requests:
            print(f"  - {req['method']} {req['path']} at time {req['timestamp']:.6f}")
            print(f"    Port: {req['sport']} -> {req['dport']}")
            print(f"    Content-Type: {req['headers'].get('Content-Type', 'N/A')}")
            print(f"    Content-Length: {req['headers'].get('Content-Length', 'N/A')}")
            if 'Cookie' in req['headers']:
                print(f"    Cookie: {req['headers']['Cookie']}")
    
    # Check for requests before upload
    if upload_requests:
        first_upload_time = upload_requests[0]['timestamp']
        requests_before = [r for r in http_requests if r['timestamp'] < first_upload_time]
        print(f"\nRequests before first upload ({len(requests_before)}):")
        for req in requests_before:
            print(f"  - {req['method']} {req['path']} (time: {req['timestamp']:.6f})")
            if 'Cookie' in req['headers'] or 'token' in str(req['headers']).lower():
                print(f"    [IMPORTANT] Contains authentication data")
    
    # Check for sequence numbers or IDs
    print("\n\nSEQUENCE/ID ANALYSIS:")
    print("-" * 80)
    sequence_patterns = ['sequence', 'seq', 'id', 'request-id', 'x-request-id', 'transaction']
    for req in http_requests:
        found_patterns = []
        for pattern in sequence_patterns:
            if pattern in str(req['headers']).lower():
                found_patterns.append(pattern)
        if found_patterns:
            print(f"\n{req['method']} {req['path']}:")
            for pattern in found_patterns:
                for key, value in req['headers'].items():
                    if pattern in key.lower():
                        print(f"  {key}: {value}")
    
    return http_requests, http_responses

def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    
    files_to_analyze = ['test1.pcapng', 'test2.pcapng']
    
    for pcap_file in files_to_analyze:
        if os.path.exists(pcap_file):
            requests, responses = analyze_packet_sequence(pcap_file)
            
            # Save detailed analysis
            output_file = pcap_file.replace('.pcapng', '_protocol_analysis.txt')
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(f"PROTOCOL ANALYSIS: {pcap_file}\n")
                f.write("="*80 + "\n\n")
                
                f.write("ALL REQUESTS WITH HEADERS:\n")
                f.write("-"*80 + "\n")
                for req in requests:
                    f.write(f"\n[{req['packet_num']}] {req['method']} {req['path']}\n")
                    f.write(f"Time: {req['timestamp']:.6f}\n")
                    f.write(f"From: {req['src']}:{req['sport']} -> {req['dst']}:{req['dport']}\n")
                    f.write("Headers:\n")
                    for key, value in req['headers'].items():
                        f.write(f"  {key}: {value}\n")
                    if req['body']:
                        f.write(f"Body length: {len(req['body'])} bytes\n")
                        body_preview = req['body'][:200].decode('utf-8', errors='ignore')
                        f.write(f"Body preview: {body_preview[:200]}...\n")
                    f.write("\n")
            
            print(f"\n[OK] Detailed analysis saved to: {output_file}\n")

if __name__ == '__main__':
    main()
