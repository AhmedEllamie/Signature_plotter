#!/usr/bin/env python3
"""
Script to send TCP packet with payload: [ESP913]/1|1|0
Based on hex dump analysis
"""
import socket

def send_tcp_packet(host, port, payload):
    """
    Send a TCP packet with the specified payload
    
    Args:
        host: Destination IP address (e.g., "192.168.48.102")
        port: Destination port (e.g., 9000)
        payload: Bytes to send
    """
    try:
        # Create a TCP socket
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(10)  # 10 second timeout
        
        print(f"Connecting to {host}:{port}...")
        sock.connect((host, port))
        print("Connected successfully!")
        
        print(f"Sending payload: {payload}")
        print(f"Payload (hex): {payload.hex()}")
        print(f"Payload length: {len(payload)} bytes")
        
        # Send the payload
        sock.sendall(payload)
        print("Payload sent successfully!")
        
        # Optionally receive response
        try:
            sock.settimeout(2)  # Shorter timeout for receiving
            response = sock.recv(4096)
            if response:
                print(f"\nResponse received ({len(response)} bytes):")
                print(f"Response (hex): {response.hex()}")
                print(f"Response (text): {response}")
            else:
                print("\nNo response received")
        except socket.timeout:
            print("\nNo response received (timeout)")
        except Exception as e:
            print(f"\nError receiving response: {e}")
        
        sock.close()
        print("\nConnection closed")
        
    except socket.timeout:
        print(f"Error: Connection timeout to {host}:{port}")
    except socket.error as e:
        print(f"Error: Could not connect to {host}:{port} - {e}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == '__main__':
    # Extract payload from hex dump
    # The payload is: [ESP913]/1|1|0\n
    # Hex: 5b 45 53 50 39 31 33 5d 2f 31 7c 31 7c 30 0a
    payload = b'[ESP913]/10|1|0\n'
    
    # Destination from hex dump
    # IP: c0 a8 30 66 = 192.168.48.102
    # Port: 23 28 = 0x2328 = 9000
    destination_host = "192.168.48.102"
    destination_port = 9000
    
    print("="*80)
    print("Sending TCP Packet")
    print("="*80)
    print(f"Destination: {destination_host}:{destination_port}")
    print(f"Payload: {payload.decode('utf-8', errors='replace')}")
    print("="*80)
    print()
    
    send_tcp_packet(destination_host, destination_port, payload)
