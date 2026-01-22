#!/usr/bin/env python3
"""
Script to extract request data from pcapng files
"""
import sys
import os

try:
    from scapy.all import rdpcap, IP, TCP, Raw
    try:
        from scapy.layers.http import HTTPRequest, HTTPResponse
        HTTP_LAYER_AVAILABLE = True
    except ImportError:
        HTTP_LAYER_AVAILABLE = False
    SCAPY_AVAILABLE = True
except ImportError:
    SCAPY_AVAILABLE = False
    HTTP_LAYER_AVAILABLE = False
    try:
        import pyshark
        PYSHARK_AVAILABLE = True
    except ImportError:
        PYSHARK_AVAILABLE = False

def extract_with_scapy(pcap_file):
    """Extract request data using scapy"""
    packets = rdpcap(pcap_file)
    requests = []
    
    for packet in packets:
        if packet.haslayer(IP) and packet.haslayer(TCP):
            # Check for HTTP request layer if available
            if HTTP_LAYER_AVAILABLE and packet.haslayer(HTTPRequest):
                http = packet[HTTPRequest]
                request_data = {
                    'method': http.Method.decode() if http.Method else 'UNKNOWN',
                    'path': http.Path.decode() if http.Path else '',
                    'host': http.Host.decode() if http.Host else '',
                    'headers': {},
                    'body': b''
                }
                
                # Extract headers
                if hasattr(http, 'headers'):
                    for header in http.headers:
                        if isinstance(header, bytes):
                            header_str = header.decode('utf-8', errors='ignore')
                            if ':' in header_str:
                                key, value = header_str.split(':', 1)
                                request_data['headers'][key.strip()] = value.strip()
                
                # Extract body if present
                if packet.haslayer(Raw):
                    request_data['body'] = packet[Raw].load
                
                requests.append({
                    'timestamp': float(packet.time),
                    'src': packet[IP].src,
                    'dst': packet[IP].dst,
                    'sport': packet[TCP].sport,
                    'dport': packet[TCP].dport,
                    'data': request_data
                })
            
            # Also check for raw HTTP data in TCP payload
            elif packet.haslayer(Raw):
                raw_data = packet[Raw].load
                try:
                    # Try to decode as HTTP request
                    http_str = raw_data.decode('utf-8', errors='ignore')
                    if http_str.startswith(('GET ', 'POST ', 'PUT ', 'DELETE ', 'PATCH ', 'HEAD ', 'OPTIONS ')):
                        lines = http_str.split('\r\n')
                        if lines:
                            request_line = lines[0].split()
                            if len(request_line) >= 2:
                                method = request_line[0]
                                path = request_line[1]
                                
                                # Parse headers
                                headers = {}
                                body_start = 0
                                for i, line in enumerate(lines[1:], 1):
                                    if not line.strip():
                                        body_start = i + 1
                                        break
                                    if ':' in line:
                                        key, value = line.split(':', 1)
                                        headers[key.strip()] = value.strip()
                                
                                # Extract body
                                body = '\r\n'.join(lines[body_start:]).encode() if body_start < len(lines) else b''
                                
                                requests.append({
                                    'timestamp': float(packet.time),
                                    'src': packet[IP].src,
                                    'dst': packet[IP].dst,
                                    'sport': packet[TCP].sport,
                                    'dport': packet[TCP].dport,
                                    'data': {
                                        'method': method,
                                        'path': path,
                                        'host': headers.get('Host', ''),
                                        'headers': headers,
                                        'body': body
                                    }
                                })
                except:
                    pass
    
    return requests

def extract_with_pyshark(pcap_file):
    """Extract request data using pyshark"""
    cap = pyshark.FileCapture(pcap_file)
    requests = []
    
    for packet in cap:
        try:
            if hasattr(packet, 'http'):
                http_layer = packet.http
                request_data = {
                    'method': getattr(http_layer, 'request_method', 'UNKNOWN'),
                    'path': getattr(http_layer, 'request_uri', ''),
                    'host': getattr(http_layer, 'host', ''),
                    'headers': {},
                    'body': b''
                }
                
                # Extract headers
                for field_name in http_layer.field_names:
                    if field_name.startswith('request_header_'):
                        header_name = field_name.replace('request_header_', '').replace('_', '-')
                        request_data['headers'][header_name] = str(getattr(http_layer, field_name))
                
                # Extract body if present
                if hasattr(http_layer, 'file_data'):
                    request_data['body'] = bytes(http_layer.file_data, 'utf-8')
                
                requests.append({
                    'timestamp': float(packet.sniff_timestamp),
                    'src': packet.ip.src,
                    'dst': packet.ip.dst,
                    'sport': packet.tcp.srcport,
                    'dport': packet.tcp.dstport,
                    'data': request_data
                })
        except:
            pass
    
    cap.close()
    return requests

def print_requests(requests, filename):
    """Print extracted requests in a readable format"""
    print(f"\n{'='*80}")
    print(f"EXTRACTED REQUESTS FROM: {filename}")
    print(f"{'='*80}\n")
    
    if not requests:
        print("No HTTP requests found in this file.\n")
        return
    
    for i, req in enumerate(requests, 1):
        print(f"--- Request #{i} ---")
        print(f"Timestamp: {req['timestamp']}")
        print(f"Source: {req['src']}:{req['sport']}")
        print(f"Destination: {req['dst']}:{req['dport']}")
        print(f"\nHTTP Request:")
        print(f"  Method: {req['data']['method']}")
        print(f"  Path: {req['data']['path']}")
        print(f"  Host: {req['data']['host']}")
        
        if req['data']['headers']:
            print(f"\n  Headers:")
            for key, value in req['data']['headers'].items():
                print(f"    {key}: {value}")
        
        if req['data']['body']:
            try:
                body_str = req['data']['body'].decode('utf-8', errors='ignore')
                print(f"\n  Body:")
                print(f"    {body_str[:500]}{'...' if len(body_str) > 500 else ''}")
            except:
                print(f"\n  Body (hex): {req['data']['body'].hex()[:200]}...")
        
        print()

def main():
    if not SCAPY_AVAILABLE and not PYSHARK_AVAILABLE:
        print("Error: Neither scapy nor pyshark is installed.")
        print("Please install one of them:")
        print("  pip install scapy")
        print("  or")
        print("  pip install pyshark")
        sys.exit(1)
    
    # Get all pcapng files in the current directory
    pcap_files = [f for f in os.listdir('.') if f.endswith('.pcapng')]
    
    if not pcap_files:
        print("No .pcapng files found in current directory")
        sys.exit(1)
    
    for pcap_file in sorted(pcap_files):
        print(f"\nProcessing {pcap_file}...")
        try:
            if SCAPY_AVAILABLE:
                requests = extract_with_scapy(pcap_file)
            else:
                requests = extract_with_pyshark(pcap_file)
            
            print_requests(requests, pcap_file)
            
            # Also save to a text file
            output_file = pcap_file.replace('.pcapng', '_extracted_requests.txt')
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(f"EXTRACTED REQUESTS FROM: {pcap_file}\n")
                f.write("="*80 + "\n\n")
                
                if not requests:
                    f.write("No HTTP requests found in this file.\n")
                else:
                    for i, req in enumerate(requests, 1):
                        f.write(f"--- Request #{i} ---\n")
                        f.write(f"Timestamp: {req['timestamp']}\n")
                        f.write(f"Source: {req['src']}:{req['sport']}\n")
                        f.write(f"Destination: {req['dst']}:{req['dport']}\n")
                        f.write(f"\nHTTP Request:\n")
                        f.write(f"  Method: {req['data']['method']}\n")
                        f.write(f"  Path: {req['data']['path']}\n")
                        f.write(f"  Host: {req['data']['host']}\n")
                        
                        if req['data']['headers']:
                            f.write(f"\n  Headers:\n")
                            for key, value in req['data']['headers'].items():
                                f.write(f"    {key}: {value}\n")
                        
                        if req['data']['body']:
                            try:
                                body_str = req['data']['body'].decode('utf-8', errors='ignore')
                                f.write(f"\n  Body:\n")
                                f.write(f"    {body_str}\n")
                            except:
                                f.write(f"\n  Body (hex): {req['data']['body'].hex()}\n")
                        
                        f.write("\n")
            
            print(f"Results saved to: {output_file}")
            
        except Exception as e:
            print(f"Error processing {pcap_file}: {e}")
            import traceback
            traceback.print_exc()

if __name__ == '__main__':
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    main()
