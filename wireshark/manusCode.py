import socket
import argparse
import time

def send_gcode_over_tcp(host, port, gcode_file_path, filename_for_command):
    try:
        # Create a TCP/IP socket
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

        # Connect the socket to the port where the server is listening
        server_address = (host, port)
        print(f"Connecting to {server_address[0]}:{server_address[1]}")
        sock.connect(server_address)
        print("Connection established.")

        # Send the G-Code file content
        with open(gcode_file_path, 'r') as f:
            gcode_lines = f.readlines()

        print(f"Sending G-Code from {gcode_file_path}...")
        for line in gcode_lines:
            # Ensure each line ends with a newline character and encode it
            data_to_send = (line.strip() + '\n').encode('utf-8')
            sock.sendall(data_to_send)
            # Optional: Add a small delay to simulate real-time streaming
            time.sleep(0.01)
            print(f"Sent: {line.strip()}")

        print("G-Code file sent successfully.")

        # Send the specific command after G-Code
        command = f"[ESP913]/{filename_for_command}|1|0\n".encode('utf-8')
        sock.sendall(command)
        print(f"Sent command: {command.decode().strip()}")

        # Optionally, receive a response from the server
        # response = sock.recv(1024)
        # print(f"Received response: {response.decode().strip()}")

    except FileNotFoundError:
        print(f"Error: G-Code file not found at {gcode_file_path}")
    except ConnectionRefusedError:
        print(f"Error: Connection refused. Is the server running on {host}:{port}?")
    except Exception as e:
        print(f"An error occurred: {e}")
    finally:
        print("Closing socket.")
        sock.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Send G-Code and a specific command over TCP.")
    parser.add_argument('--host', type=str, required=True, help='The target IP address or hostname.')
    parser.add_argument('--port', type=int, required=True, help='The target TCP port.')
    parser.add_argument('--gcode_file', type=str, required=True, help='Path to the G-Code file to send.')
    parser.add_argument('--filename_cmd', type=str, default='10', help='The filename to use in the [ESP913] command (e.g., 10).')

    args = parser.parse_args()

    send_gcode_over_tcp(args.host, args.port, args.gcode_file, args.filename_cmd)