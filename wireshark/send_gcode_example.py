#!/usr/bin/env python3
"""
Example script showing how to send G-code directly to the printer
Based on analysis of test1.pcapng and test2.pcapng
Supports both HTTP and TCP protocols
"""
import requests
import uuid
import socket
import time

def send_gcode(printer_ip, gcode_content, clear_path="/", auto_execute=False, file_number=10, send_tcp_trigger_after=True, tcp_port=9000):
    """
    Send G-code directly to the printer upload endpoint via HTTP, then optionally trigger via TCP
    
    Args:
        printer_ip: IP address of the printer (e.g., "192.168.48.102")
        gcode_content: String containing G-code commands
        clear_path: Path for the "clear" parameter (default: "/")
                     Try: "/" (original), "1" (might execute), "0" (queue only), "" (empty)
        auto_execute: If True, tries different clear values that might trigger execution
        file_number: File number to use in filename (default: 10) - must match TCP trigger number
        send_tcp_trigger_after: If True, sends TCP trigger after successful HTTP upload (default: True)
        tcp_port: TCP port for trigger (default: 9000)
    """
    
    url = f"http://{printer_ip}/upload"
    
    # Generate a random boundary (like in the captures)
    boundary = uuid.uuid4().hex[:30]
    
    # Build multipart form data
    files = {
        'clear': (None, clear_path),
        'path': (None, ''),  # Can be empty
        'myfile[]': (f'/{file_number}', gcode_content)  # Filename uses file_number
    }
    
    headers = {
        'User-Agent': 'Apache-HttpClient/4.5.8 (Java/1.8.0_152)',
        'Connection': 'Keep-Alive',
        'Accept-Encoding': 'gzip,deflate'
    }
    
    print(f"Sending G-code to {url}")
    print(f"Boundary: {boundary}")
    print(f"Clear parameter: '{clear_path}'")
    print(f"G-code length: {len(gcode_content)} bytes")
    print(f"Number of lines: {len(gcode_content.splitlines())}")
    
    try:
        response = requests.post(
            url,
            files=files,
            headers=headers,
            timeout=10
        )
        
        print(f"\nResponse Status: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        print(f"Response Body: {response.text[:500]}")
        
        # Interpret the response
        print("\n" + "="*80)
        upload_success = False
        if response.status_code == 200:
            if len(response.text) == 0:
                print("✓ SUCCESS! G-code uploaded successfully!")
                print("  The printer accepted your G-code.")
                print("  An empty response body with status 200 means success.")
                upload_success = True
            else:
                print(f"✓ SUCCESS! Response: {response.text[:200]}")
                upload_success = True
        elif response.status_code == 400:
            print("✗ BAD REQUEST - Check your G-code format")
        elif response.status_code == 404:
            print("✗ NOT FOUND - Check the printer IP address")
        elif response.status_code == 500:
            print("✗ SERVER ERROR - Printer may be having issues")
        else:
            print(f"⚠ Unexpected status code: {response.status_code}")
        print("="*80)
        
        # If upload was successful and trigger is enabled, send TCP trigger
        if upload_success and send_tcp_trigger_after:
            print("\n" + "="*80)
            print("HTTP Upload Successful - Now sending TCP trigger to execute G-code")
            print("="*80)
            time.sleep(0.1)  # Small delay between HTTP and TCP
            
            try:
                # Create a new TCP connection for the trigger
                trigger_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                trigger_sock.settimeout(10)
                trigger_sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                
                print(f"Connecting to {printer_ip}:{tcp_port} for trigger...")
                trigger_sock.connect((printer_ip, tcp_port))
                print("Connected for trigger!")
                
                # Send trigger
                trigger_sent = send_tcp_trigger(trigger_sock, file_number, port=tcp_port)
                
                # Wait a moment for printer to process trigger before closing
                time.sleep(0.2)
                
                # Optionally try to receive any response from printer
                try:
                    trigger_sock.settimeout(1)  # Short timeout for response
                    response = trigger_sock.recv(1024)
                    if response:
                        print(f"Printer response: {response.decode('utf-8', errors='replace')}")
                except socket.timeout:
                    pass  # No response is OK
                except:
                    pass  # Ignore other errors
                
                # Gracefully close the connection (shutdown before close to avoid RST)
                try:
                    trigger_sock.shutdown(socket.SHUT_RDWR)  # Graceful shutdown
                except:
                    pass  # Ignore if already closed
                
                # Close trigger connection
                trigger_sock.close()
                
                if trigger_sent:
                    print("\n✓ Complete! G-code uploaded via HTTP and trigger sent via TCP")
                    print("  The printer should now be executing your G-code.")
                else:
                    print("\n⚠ G-code uploaded but trigger may have failed")
                    print("  Check your printer status.")
                    
            except Exception as e:
                print(f"\n✗ ERROR: Failed to send TCP trigger: {e}")
                print("  G-code was uploaded but may not execute automatically.")
                print("  You may need to manually trigger execution.")
            print("="*80)
        elif upload_success:
            print("\n  Note: G-code uploaded. Trigger not sent (send_tcp_trigger_after=False)")
            print("  Check your printer to see if it's processing the G-code.")
        
        return response
        
    except requests.exceptions.RequestException as e:
        print(f"Error sending request: {e}")
        return None

def send_tcp_trigger(sock, file_number, port=9000):
    """
    Send TCP trigger command: [ESP913]/<file_number>|1|0\n
    
    Args:
        sock: Connected TCP socket (must be connected to port 9000)
        file_number: File number to use in trigger (must match HTTP filename number)
        port: Port number for logging purposes (default: 9000)
    """
    trigger = f"[ESP913]/{file_number}|1|0\n".encode('utf-8')
    print(f"\n{'='*80}")
    print(f"SENDING TRIGGER COMMAND")
    print(f"{'='*80}")
    print(f"Trigger command: [ESP913]/{file_number}|1|0")
    print(f"Trigger (hex): {trigger.hex()}")
    print(f"Trigger (bytes): {len(trigger)} bytes")
    print(f"Port: {port} (TCP)")
    try:
        # Check if socket is still valid
        if sock is None:
            print("ERROR: Socket is None!")
            return False
        
        # Verify socket is connected
        try:
            peer_addr = sock.getpeername()
            print(f"Socket connected to: {peer_addr[0]}:{peer_addr[1]}")
            if peer_addr[1] != port:
                print(f"WARNING: Socket port {peer_addr[1]} does not match expected port {port}!")
        except:
            print("WARNING: Could not get socket peer address")
        
        bytes_sent = sock.sendall(trigger)
        if bytes_sent is None:  # sendall returns None on success
            print("✓ Trigger sent successfully!")
            print(f"{'='*80}\n")
            return True
        else:
            print(f"WARNING: sendall returned {bytes_sent}")
            return False
    except socket.error as e:
        print(f"✗ ERROR sending trigger: {e}")
        print(f"{'='*80}\n")
        return False
    except Exception as e:
        print(f"✗ UNEXPECTED ERROR sending trigger: {e}")
        print(f"{'='*80}\n")
        return False

def send_gcode_tcp(printer_ip, gcode_content, port=9000, format_payload=False, chunk_size=512, delay_between_chunks=0.01, file_number=10, send_trigger=True):
    """
    Send G-code directly to the printer over TCP
    
    Args:
        printer_ip: IP address of the printer (e.g., "192.168.48.102")
        gcode_content: String containing G-code commands
        port: TCP port to connect to (default: 9000) - MUST be 9000 for trigger to work
        format_payload: If True, formats as [ESP913]/<path>|1|0\n, else sends raw G-code
        chunk_size: Size of chunks to send (default: 512 bytes) - smaller for ESP microcontrollers
        delay_between_chunks: Delay in seconds between chunks (default: 0.01s) - helps prevent TCP window full
        file_number: File number to use in trigger (default: 10) - must match HTTP filename number
        send_trigger: If True, sends trigger command [ESP913]/<file_number>|1|0\n after G-code on port 9000 (default: True)
    
    Note: The trigger is sent on the SAME TCP connection (port 9000), NOT port 80!
    """
    try:
        # Create a TCP socket
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(10)  # 10 second timeout
        
        # Set TCP_NODELAY to disable Nagle's algorithm for faster small packet transmission
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        
        print(f"Connecting to {printer_ip}:{port} over TCP...")
        sock.connect((printer_ip, port))
        print("Connected successfully!")
        
        if format_payload:
            # Format similar to the TCP packet example: [ESP913]/<path>|1|0\n
            # Using the G-code content as the path, or a reference
            # For now, we'll send it as a path reference, but you can modify this
            payload = f"[ESP913]/{gcode_content}|1|0\n".encode('utf-8')
        else:
            # Send raw G-code
            payload = gcode_content.encode('utf-8')
        
        print(f"G-code length: {len(gcode_content)} bytes")
        print(f"Number of lines: {len(gcode_content.splitlines())}")
        print(f"Payload length: {len(payload)} bytes")
        print(f"Sending payload in chunks of {chunk_size} bytes...")
        
        # Send the payload in chunks to avoid TCP window full errors on ESP microcontrollers
        total_sent = 0
        while total_sent < len(payload):
            chunk = payload[total_sent:total_sent + chunk_size]
            try:
                sent = sock.send(chunk)
                if sent == 0:
                    raise RuntimeError("Socket connection broken")
                total_sent += sent
                
                # Small delay between chunks to allow ESP to process and update TCP window
                if total_sent < len(payload) and delay_between_chunks > 0:
                    time.sleep(delay_between_chunks)
                    
            except socket.error as e:
                print(f"\nError sending chunk at offset {total_sent}: {e}")
                raise
        
        print(f"Payload sent successfully! ({total_sent}/{len(payload)} bytes)")
        
        # Send trigger command after G-code (if enabled)
        # IMPORTANT: Trigger must be sent on port 9000 (same TCP connection as G-code)
        trigger_sent = False
        if send_trigger:
            print(f"\nPreparing to send trigger (send_trigger={send_trigger}, file_number={file_number})...")
            print(f"Using existing TCP connection on port {port}")
            time.sleep(0.05)  # Small delay before trigger
            try:
                trigger_sent = send_tcp_trigger(sock, file_number, port=port)
                if not trigger_sent:
                    print("WARNING: Trigger send returned False")
            except Exception as e:
                print(f"ERROR: Exception while sending trigger: {e}")
        else:
            print(f"\nTrigger not sent (send_trigger={send_trigger})")
        
        # Optionally receive response
        response = None
        try:
            sock.settimeout(2)  # Shorter timeout for receiving
            response = sock.recv(4096)
            if response:
                print(f"\nResponse received ({len(response)} bytes):")
                print(f"Response (hex): {response.hex()}")
                try:
                    print(f"Response (text): {response.decode('utf-8', errors='replace')}")
                except:
                    print(f"Response (raw): {response}")
            else:
                print("\nNo response received")
        except socket.timeout:
            print("\nNo response received (timeout)")
        except Exception as e:
            print(f"\nError receiving response: {e}")
        
        sock.close()
        print("\nConnection closed")
        
        # Interpret the response
        print("\n" + "="*80)
        if response and len(response) > 0:
            print("✓ SUCCESS! G-code sent over TCP!")
            print("  Check your printer to see if it's processing the G-code.")
        else:
            print("✓ G-code sent over TCP (no response received)")
            print("  This may be normal - check your printer status.")
        print("="*80)
        
        return response
        
    except socket.timeout:
        print(f"\n✗ Error: Connection timeout to {printer_ip}:{port}")
        print("="*80)
        return None
    except socket.error as e:
        print(f"\n✗ Error: Could not connect to {printer_ip}:{port} - {e}")
        print("="*80)
        return None
    except Exception as e:
        print(f"\n✗ Error: {e}")
        print("="*80)
        return None

def send_gcode_from_file(printer_ip, gcode_file_path, protocol='http', tcp_port=9000, format_payload=False, chunk_size=512, delay_between_chunks=0.01, file_number=10, send_trigger=True, send_tcp_trigger_after=True):
    """
    Send G-code from a file
    
    Args:
        printer_ip: IP address of the printer
        gcode_file_path: Path to the G-code file
        protocol: 'http' or 'tcp' (default: 'http')
                  - 'http': Upload via HTTP, then send TCP trigger if send_tcp_trigger_after=True
                  - 'tcp': Send G-code and trigger via TCP
        tcp_port: TCP port to use for trigger or TCP protocol (default: 9000)
        format_payload: For TCP, whether to format payload (default: False)
        chunk_size: Size of chunks to send for TCP (default: 512 bytes)
        delay_between_chunks: Delay between chunks for TCP (default: 0.01s)
        file_number: File number to use in filename/trigger (default: 10) - must match between HTTP and TCP
        send_trigger: For TCP protocol, whether to send trigger after G-code (default: True)
        send_tcp_trigger_after: For HTTP protocol, whether to send TCP trigger after upload (default: True)
    """
    try:
        with open(gcode_file_path, 'r', encoding='utf-8') as f:
            gcode_content = f.read()
        
        if protocol.lower() == 'tcp':
            return send_gcode_tcp(printer_ip, gcode_content, port=tcp_port, format_payload=format_payload, 
                                 chunk_size=chunk_size, delay_between_chunks=delay_between_chunks,
                                 file_number=file_number, send_trigger=send_trigger)
        else:
            return send_gcode(printer_ip, gcode_content, file_number=file_number, 
                            send_tcp_trigger_after=send_tcp_trigger_after, tcp_port=tcp_port)
    except FileNotFoundError:
        print(f"Error: File not found: {gcode_file_path}")
        return None
    except Exception as e:
        print(f"Error reading file: {e}")
        return None

if __name__ == '__main__':
    # Example usage
    printer_ip = "192.168.48.102"
    
    # Choose protocol: 'http' or 'tcp'
    # 'http': Upload via HTTP, then automatically send TCP trigger (recommended)
    # 'tcp': Send G-code and trigger via TCP only
    protocol = 'http'  # Change to 'tcp' to use TCP instead
    
    # File number - must match between HTTP filename and TCP trigger
    file_number = 10  # Change to match your needs (e.g., 9 as in the wireshark example)
    
    # HTTP + TCP trigger settings (when protocol='http')
    send_tcp_trigger_after = True  # Automatically send TCP trigger after successful HTTP upload
    
    # TCP settings (only used when protocol='tcp' or for trigger)
    # IMPORTANT: Port MUST be 9000 for trigger to work (NOT port 80!)
    tcp_port = 9000
    format_payload = False  # Set to False to send raw G-code over TCP
    chunk_size = 512  # Chunk size for ESP microcontrollers (smaller buffer) - reduce if still getting TCP window full
    delay_between_chunks = 0.01  # Delay in seconds between chunks (increase if still getting TCP window full)
    send_trigger = True  # Send trigger command [ESP913]/<file_number>|1|0\n after G-code over TCP
    
    # Option 1: Send G-code from extracted file
    print("="*80)
    print(f"Example: Sending G-code from test1_gcode.txt via {protocol.upper()}")
    print("="*80)
    
    # Read the G-code (skip the header lines)
    try:
        with open('output.txt', 'r', encoding='utf-8') as f:
            lines = f.readlines()
            # Skip header lines (lines starting with G-CODE, =, or empty)
            gcode_lines = [line for line in lines if line.strip() and not line.startswith('G-CODE') and not line.startswith('=')]
            gcode_content = ''.join(gcode_lines)
            
            if gcode_content.strip():
                if protocol.lower() == 'tcp':
                    send_gcode_tcp(printer_ip, gcode_content, port=tcp_port, format_payload=format_payload,
                                 chunk_size=chunk_size, delay_between_chunks=delay_between_chunks,
                                 file_number=file_number, send_trigger=send_trigger)
                else:
                    send_gcode(printer_ip, gcode_content, file_number=file_number,
                             send_tcp_trigger_after=send_tcp_trigger_after, tcp_port=tcp_port)
            else:
                print("No G-code found in file")
    except FileNotFoundError:
        print("test1_gcode.txt not found. Using example G-code instead.")
        
        # Option 2: Send example G-code
        example_gcode = """G21
G90
G1 E0.0F6000
G0X133.110Y145.836F6000
G1 E8.0F6000
G1X133.702Y144.938F5000
G1X134.296Y143.736F5000
"""
        if protocol.lower() == 'tcp':
            send_gcode_tcp(printer_ip, example_gcode, port=tcp_port, format_payload=format_payload,
                         chunk_size=chunk_size, delay_between_chunks=delay_between_chunks,
                         file_number=file_number, send_trigger=send_trigger)
        else:
            send_gcode(printer_ip, example_gcode, file_number=file_number,
                     send_tcp_trigger_after=send_tcp_trigger_after, tcp_port=tcp_port)
