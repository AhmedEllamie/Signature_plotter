#!/usr/bin/env python3
"""
Script to trigger printing the last uploaded G-code
Based on test1_repeatedthelast.pcapng analysis
"""
import requests

def trigger_print_last(external_server="154.85.41.14", session_cookie=None):
    """
    Trigger the printer to print the last uploaded G-code
    
    Args:
        external_server: IP/domain of the external controller server
        session_cookie: JSESSIONID cookie value (optional, may work without it)
    """
    
    url = f"http://{external_server}/kvenjoyweb/cgi_bin"
    
    # The trigger payload from test1_repeatedthelast.pcapng
    trigger_payload = "LUU5RDUtNEM0OUVGNDhDOepbiq2BaL17VII99lHUoZjj7s9nWztl9w=="
    
    headers = {
        'Content-Type': 'text/plain; charset=ISO-8859-1',
        'User-Agent': 'Apache-HttpClient/4.5.8 (Java/1.8.0_152)',
        'Connection': 'Keep-Alive',
        'Accept-Encoding': 'gzip,deflate'
    }
    
    # Add session cookie if provided
    if session_cookie:
        headers['Cookie'] = f'JSESSIONID={session_cookie}'
    
    print("="*80)
    print("TRIGGERING PRINT - Repeat Last Uploaded G-code")
    print("="*80)
    print(f"\nSending trigger command to: {url}")
    print(f"Payload: {trigger_payload}")
    if session_cookie:
        print(f"Session Cookie: {session_cookie}")
    else:
        print("Session Cookie: None (trying without)")
    
    try:
        response = requests.post(
            url,
            data=trigger_payload,
            headers=headers,
            timeout=10
        )
        
        print(f"\nResponse Status: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        print(f"Response Body: {response.text[:500]}")
        
        # Interpret response
        print("\n" + "="*80)
        if response.status_code == 200:
            print("[OK] Trigger command sent successfully!")
            print("Check your printer to see if it started printing.")
            if response.text:
                print(f"Server response: {response.text[:200]}")
        elif response.status_code == 401 or response.status_code == 403:
            print("[AUTH] Authentication required!")
            print("You may need a valid JSESSIONID cookie.")
            print("Try getting a session by sending the initial cgi_bin request first.")
        elif response.status_code == 404:
            print("[ERROR] Endpoint not found!")
            print("The external server might not be accessible or the endpoint changed.")
        else:
            print(f"[WARNING] Unexpected status: {response.status_code}")
        print("="*80)
        
        return response
        
    except requests.exceptions.RequestException as e:
        print(f"\n[ERROR] Failed to send trigger command: {e}")
        print("\nPossible issues:")
        print("  1. External server (154.85.41.14) might not be accessible")
        print("  2. Network connectivity issue")
        print("  3. Server might require authentication")
        return None

def send_initial_request(external_server="154.85.41.14"):
    """
    Send the initial cgi_bin request to establish a session
    This might be needed before sending the trigger
    """
    url = f"http://{external_server}/kvenjoyweb/cgi_bin"
    
    # Initial payload from test1.pcapng
    initial_payload = "LUU5RDUtNEM0OUVGNDhDOTA2L6APlRMcRGVFO8F7fDzM0kwMYOgY9A=="
    
    headers = {
        'Content-Type': 'text/plain; charset=ISO-8859-1',
        'User-Agent': 'Apache-HttpClient/4.5.8 (Java/1.8.0_152)',
        'Connection': 'Keep-Alive',
        'Accept-Encoding': 'gzip,deflate'
    }
    
    print(f"\nSending initial request to establish session...")
    try:
        response = requests.post(url, data=initial_payload, headers=headers, timeout=10)
        
        # Extract session cookie from response
        session_cookie = None
        if 'Set-Cookie' in response.headers:
            cookie_header = response.headers['Set-Cookie']
            if 'JSESSIONID=' in cookie_header:
                session_cookie = cookie_header.split('JSESSIONID=')[1].split(';')[0]
                print(f"Got session cookie: {session_cookie}")
        
        return session_cookie, response
    except Exception as e:
        print(f"Error sending initial request: {e}")
        return None, None

if __name__ == '__main__':
    print("="*80)
    print("PRINTER TRIGGER SCRIPT")
    print("="*80)
    print("\nThis script sends the command to trigger printing the last uploaded G-code.")
    print("\nIMPORTANT: Make sure you've already uploaded G-code to the printer first!")
    print("Use send_gcode_example.py to upload G-code, then run this script.")
    
    # Try to get a session first
    print("\n" + "-"*80)
    print("Step 1: Establishing session (optional)...")
    print("-"*80)
    session_cookie, _ = send_initial_request()
    
    # Send trigger
    print("\n" + "-"*80)
    print("Step 2: Sending trigger command...")
    print("-"*80)
    trigger_print_last(session_cookie=session_cookie)
    
    print("\n" + "="*80)
    print("Done! Check your printer to see if it started printing.")
    print("="*80)
