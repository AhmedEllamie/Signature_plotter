#!/usr/bin/env python3
"""
Check for execution triggers or commands after upload
"""
import os
from scapy.all import rdpcap, IP, TCP, Raw
import re

def analyze_post_upload_activity(pcap_file):
    """Analyze all activity after the upload request"""
    print(f"\n{'='*80}")
    print(f"ANALYZING POST-UPLOAD ACTIVITY: {pcap_file}")
    print(f"{'='*80}\n")
    
    packets = rdpcap(pcap_file)
    upload_packet = None
    upload_time = None
    
    # Find the upload request
    for i, packet in enumerate(packets):
        if packet.haslayer(IP) and packet.haslayer(TCP) and packet.haslayer(Raw):
            raw_data = packet[Raw].load
            try:
                http_str = raw_data.decode('utf-8', errors='ignore')
                if '/upload' in http_str and 'POST' in http_str:
                    upload_packet = i
                    upload_time = float(packet.time)
                    print(f"Found upload request at packet #{i+1}, time: {upload_time:.6f}")
                    print(f"  From: {packet[IP].src}:{packet[TCP].sport}")
                    print(f"  To: {packet[IP].dst}:{packet[TCP].dport}")
                    break
            except:
                pass
    
    if upload_packet is None:
        print("No upload request found!")
        return
    
    # Analyze all packets after upload
    print(f"\nAnalyzing {len(packets) - upload_packet - 1} packets after upload...")
    print("-" * 80)
    
    post_upload_requests = []
    post_upload_responses = []
    all_activity = []
    
    for i in range(upload_packet + 1, len(packets)):
        packet = packets[i]
        if packet.haslayer(IP) and packet.haslayer(TCP):
            timestamp = float(packet.time)
            time_diff = timestamp - upload_time
            
            src = packet[IP].src
            dst = packet[IP].dst
            sport = packet[TCP].sport
            dport = packet[TCP].dport
            
            # Check if this is related to the upload (same connection or same IPs)
            upload_src = packets[upload_packet][IP].src
            upload_dst = packets[upload_packet][IP].dst
            upload_sport = packets[upload_packet][TCP].sport
            upload_dport = packets[upload_packet][TCP].dport
            
            is_related = (
                (src == upload_src and dst == upload_dst and sport == upload_sport and dport == upload_dport) or
                (src == upload_dst and dst == upload_src and sport == upload_dport and dport == upload_sport) or
                (dst == upload_dst)  # Any request to the printer
            )
            
            if packet.haslayer(Raw):
                raw_data = packet[Raw].load
                try:
                    http_str = raw_data.decode('utf-8', errors='ignore')
                    
                    # Check for HTTP request
                    if http_str.startswith(('GET ', 'POST ', 'PUT ', 'DELETE ', 'PATCH ')):
                        first_line = http_str.split('\n')[0] if '\n' in http_str else http_str.split('\r\n')[0]
                        method_path = first_line.split(' ')[:2] if ' ' in first_line else ['UNKNOWN', '']
                        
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
                        
                        request_info = {
                            'packet_num': i + 1,
                            'time': timestamp,
                            'time_diff': time_diff,
                            'src': src,
                            'dst': dst,
                            'sport': sport,
                            'dport': dport,
                            'method': method_path[0],
                            'path': method_path[1] if len(method_path) > 1 else '',
                            'headers': headers,
                            'is_related': is_related
                        }
                        
                        post_upload_requests.append(request_info)
                        all_activity.append({
                            'type': 'REQUEST',
                            'info': request_info
                        })
                        
                        print(f"\n[+{time_diff:.3f}s] REQUEST #{len(post_upload_requests)}")
                        print(f"  Packet: #{i+1}")
                        print(f"  {method_path[0]} {method_path[1] if len(method_path) > 1 else ''}")
                        print(f"  From: {src}:{sport} -> {dst}:{dport}")
                        print(f"  Related to upload: {is_related}")
                        if headers:
                            print(f"  Key headers:")
                            for key in ['Host', 'Content-Type', 'Cookie', 'Authorization', 'X-', 'User-Agent']:
                                for hkey, hval in headers.items():
                                    if key.lower() in hkey.lower():
                                        print(f"    {hkey}: {hval[:100]}")
                    
                    # Check for HTTP response
                    elif http_str.startswith('HTTP/'):
                        status_parts = http_str.split(' ')[:3]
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
                        
                        response_info = {
                            'packet_num': i + 1,
                            'time': timestamp,
                            'time_diff': time_diff,
                            'src': src,
                            'dst': dst,
                            'sport': sport,
                            'dport': dport,
                            'status': status_code,
                            'headers': headers,
                            'is_related': is_related
                        }
                        
                        post_upload_responses.append(response_info)
                        all_activity.append({
                            'type': 'RESPONSE',
                            'info': response_info
                        })
                        
                        print(f"\n[+{time_diff:.3f}s] RESPONSE #{len(post_upload_responses)}")
                        print(f"  Packet: #{i+1}")
                        print(f"  HTTP {status_code}")
                        print(f"  From: {src}:{sport} -> {dst}:{dport}")
                        print(f"  Related to upload: {is_related}")
                        if 'Content-Type' in headers:
                            print(f"  Content-Type: {headers['Content-Type']}")
                        if 'Content-Length' in headers:
                            print(f"  Content-Length: {headers['Content-Length']}")
                
                except:
                    # Check for raw data that might be commands
                    if is_related and len(raw_data) < 200:
                        try:
                            text = raw_data.decode('utf-8', errors='ignore')
                            if any(cmd in text for cmd in ['G', 'M', 'start', 'print', 'execute', 'run']):
                                print(f"\n[+{time_diff:.3f}s] POSSIBLE COMMAND")
                                print(f"  Packet: #{i+1}")
                                print(f"  Data: {text[:200]}")
                        except:
                            pass
    
    # Summary
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    print(f"\nTotal requests after upload: {len(post_upload_requests)}")
    print(f"Total responses after upload: {len(post_upload_responses)}")
    
    if post_upload_requests:
        print("\nRequests to printer (upload_dst):")
        printer_requests = [r for r in post_upload_requests if r['dst'] == upload_dst]
        for req in printer_requests:
            print(f"  - {req['method']} {req['path']} (after {req['time_diff']:.3f}s)")
            if 'start' in req['path'].lower() or 'print' in req['path'].lower() or 'execute' in req['path'].lower():
                print(f"    *** POTENTIAL TRIGGER ENDPOINT! ***")
    
    # Check for G-code commands in subsequent packets
    print("\nChecking for G-code execution commands...")
    gcode_commands = []
    for activity in all_activity:
        if activity['type'] == 'REQUEST':
            info = activity['info']
            if info['is_related']:
                # Check if request body contains G-code
                packet_idx = info['packet_num'] - 1
                if packet_idx < len(packets):
                    packet = packets[packet_idx]
                    if packet.haslayer(Raw):
                        try:
                            http_str = packet[Raw].load.decode('utf-8', errors='ignore')
                            if '\r\n\r\n' in http_str:
                                body = http_str.split('\r\n\r\n', 1)[1]
                                if re.search(r'^[GM]\d+', body, re.MULTILINE):
                                    gcode_commands.append({
                                        'request': info,
                                        'body': body[:500]
                                    })
                        except:
                            pass
    
    if gcode_commands:
        print(f"\nFound {len(gcode_commands)} requests with G-code commands:")
        for cmd in gcode_commands:
            print(f"  - {cmd['request']['method']} {cmd['request']['path']}")
            print(f"    G-code: {cmd['body'][:200]}...")
    else:
        print("  No G-code execution commands found after upload")
    
    return post_upload_requests, post_upload_responses

def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    
    files_to_analyze = ['test1.pcapng', 'test2.pcapng']
    
    for pcap_file in files_to_analyze:
        if os.path.exists(pcap_file):
            requests, responses = analyze_post_upload_activity(pcap_file)
            
            # Save detailed analysis
            output_file = pcap_file.replace('.pcapng', '_post_upload_analysis.txt')
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(f"POST-UPLOAD ACTIVITY ANALYSIS: {pcap_file}\n")
                f.write("="*80 + "\n\n")
                
                f.write("ALL REQUESTS AFTER UPLOAD:\n")
                f.write("-"*80 + "\n")
                for req in requests:
                    f.write(f"\n[{req['packet_num']}] {req['method']} {req['path']}\n")
                    f.write(f"Time: +{req['time_diff']:.6f}s after upload\n")
                    f.write(f"From: {req['src']}:{req['sport']} -> {req['dst']}:{req['dport']}\n")
                    f.write(f"Related: {req['is_related']}\n")
                    f.write("Headers:\n")
                    for key, value in req['headers'].items():
                        f.write(f"  {key}: {value}\n")
                    f.write("\n")
            
            print(f"\n[OK] Detailed analysis saved to: {output_file}\n")

if __name__ == '__main__':
    main()
