#!/usr/bin/env python3
"""
Compare test1.pcapng and test1_repeatedthelast.pcapng to understand the sequence
"""
import os
from scapy.all import rdpcap, IP, TCP, Raw

def get_all_requests(pcap_file):
    """Extract all HTTP requests from a pcap file"""
    packets = rdpcap(pcap_file)
    requests = []
    
    for i, packet in enumerate(packets):
        if packet.haslayer(IP) and packet.haslayer(TCP) and packet.haslayer(Raw):
            raw_data = packet[Raw].load
            try:
                http_str = raw_data.decode('utf-8', errors='ignore')
                
                if http_str.startswith(('GET ', 'POST ', 'PUT ', 'DELETE ')):
                    first_line = http_str.split('\n')[0] if '\n' in http_str else http_str.split('\r\n')[0]
                    parts = first_line.split(' ')
                    method = parts[0]
                    path = parts[1] if len(parts) > 1 else ''
                    
                    timestamp = float(packet.time)
                    src = packet[IP].src
                    dst = packet[IP].dst
                    
                    # Extract body
                    body = ''
                    if '\r\n\r\n' in http_str:
                        _, body = http_str.split('\r\n\r\n', 1)
                    elif '\n\n' in http_str:
                        _, body = http_str.split('\n\n', 1)
                    
                    requests.append({
                        'packet': i + 1,
                        'timestamp': timestamp,
                        'method': method,
                        'path': path,
                        'src': src,
                        'dst': dst,
                        'body': body[:200] if body else ''
                    })
            except:
                pass
    
    return requests

def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    
    print("="*80)
    print("COMPARING SEQUENCES")
    print("="*80)
    
    # Get requests from test1 (full sequence)
    print("\n1. test1.pcapng - Full sequence:")
    print("-"*80)
    test1_requests = get_all_requests('test1.pcapng')
    for req in test1_requests:
        print(f"  [{req['packet']}] {req['method']} {req['path']}")
        print(f"      Time: {req['timestamp']:.6f}")
        print(f"      From: {req['src']} -> {req['dst']}")
        if '/upload' in req['path']:
            print(f"      *** UPLOAD TO PRINTER ***")
        print()
    
    # Get requests from test1_repeatedthelast
    print("\n2. test1_repeatedthelast.pcapng - Repeat last sequence:")
    print("-"*80)
    repeated_requests = get_all_requests('test1_repeatedthelast.pcapng')
    for req in repeated_requests:
        print(f"  [{req['packet']}] {req['method']} {req['path']}")
        print(f"      Time: {req['timestamp']:.6f}")
        print(f"      From: {req['src']} -> {req['dst']}")
        print(f"      Body: {req['body']}")
        print()
    
    # Compare
    print("\n" + "="*80)
    print("ANALYSIS")
    print("="*80)
    
    print("\nIn test1.pcapng, the sequence was:")
    print("  1. POST /kvenjoyweb/cgi_bin (external server)")
    print("  2. GET /browsernetworktime (Microsoft)")
    print("  3. POST /kvenjoyweb/drawsoftapp (external server)")
    print("  4. POST /upload (PRINTER - uploads G-code)")
    
    print("\nIn test1_repeatedthelast.pcapng:")
    print(f"  Only 1 request: POST /kvenjoyweb/cgi_bin (external server)")
    
    print("\nKEY OBSERVATION:")
    print("  The 'repeated last' file only contains the cgi_bin request,")
    print("  which is the FIRST request in the original sequence.")
    print("  This suggests the trigger might be:")
    print("  1. The cgi_bin request itself (with different payload)")
    print("  2. Or the printer auto-executes after receiving the cgi_bin command")
    
    # Check if the body is different
    if test1_requests and repeated_requests:
        test1_cgi = [r for r in test1_requests if 'cgi_bin' in r['path']]
        repeated_cgi = [r for r in repeated_requests if 'cgi_bin' in r['path']]
        
        if test1_cgi and repeated_cgi:
            print("\n" + "-"*80)
            print("COMPARING cgi_bin REQUESTS:")
            print("-"*80)
            print(f"\ntest1.pcapng cgi_bin body: {test1_cgi[0]['body']}")
            print(f"\ntest1_repeatedthelast.pcapng cgi_bin body: {repeated_cgi[0]['body']}")
            
            if test1_cgi[0]['body'] != repeated_cgi[0]['body']:
                print("\n*** BODIES ARE DIFFERENT! ***")
                print("The payload in the 'repeated last' request is different.")
                print("This different payload might be the trigger command!")
            else:
                print("\nBodies are the same (both base64 encoded).")
                print("The difference might be in the decoded content.")

if __name__ == '__main__':
    main()
