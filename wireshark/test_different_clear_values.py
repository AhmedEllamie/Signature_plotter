#!/usr/bin/env python3
"""
Test different 'clear' parameter values to see if any trigger execution
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from send_gcode_example import send_gcode

def test_clear_values(printer_ip, gcode_content):
    """Test different clear parameter values"""
    
    # Example G-code
    if not gcode_content:
        gcode_content = """G21
G90
G28
G1 X10 Y10 F3000
"""
    
    print("="*80)
    print("TESTING DIFFERENT 'clear' PARAMETER VALUES")
    print("="*80)
    print("\nBased on analysis, the 'clear' parameter might control execution behavior.")
    print("Testing different values to see if any trigger automatic execution...\n")
    
    # Test values to try
    test_values = [
        ("/", "Original value from captures"),
        ("1", "Might mean 'execute' or 'start'"),
        ("0", "Might mean 'queue only' or 'don't execute'"),
        ("", "Empty - might mean 'append' or 'queue'"),
        ("start", "Literal 'start' command"),
        ("execute", "Literal 'execute' command"),
        ("auto", "Might trigger auto-execution"),
    ]
    
    results = []
    
    for clear_val, description in test_values:
        print(f"\n{'='*80}")
        print(f"Test: clear = '{clear_val}'")
        print(f"Description: {description}")
        print(f"{'='*80}")
        
        try:
            response = send_gcode(printer_ip, gcode_content, clear_path=clear_val)
            
            if response:
                results.append({
                    'clear': clear_val,
                    'status': response.status_code,
                    'success': response.status_code == 200,
                    'description': description
                })
                
                if response.status_code == 200:
                    print(f"\n✓ SUCCESS: clear='{clear_val}' was accepted")
                    print("  Check your printer to see if it started executing!")
                else:
                    print(f"\n✗ FAILED: clear='{clear_val}' returned status {response.status_code}")
            else:
                results.append({
                    'clear': clear_val,
                    'status': 'ERROR',
                    'success': False,
                    'description': description
                })
                print(f"\n✗ ERROR: Failed to send with clear='{clear_val}'")
        except Exception as e:
            print(f"\n✗ EXCEPTION: {e}")
            results.append({
                'clear': clear_val,
                'status': 'EXCEPTION',
                'success': False,
                'description': description
            })
    
    # Summary
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    print("\nResults:")
    for result in results:
        status_icon = "✓" if result['success'] else "✗"
        print(f"  {status_icon} clear='{result['clear']}': {result['status']} - {result['description']}")
    
    successful = [r for r in results if r['success']]
    print(f"\n{len(successful)} out of {len(results)} values were accepted by the printer.")
    
    if successful:
        print("\nAll successful values returned 200 OK, but execution behavior is unknown.")
        print("Check your printer to see which (if any) triggered execution.")
    
    print("\n" + "="*80)
    print("IMPORTANT NOTES:")
    print("="*80)
    print("1. A 200 OK response means the upload was accepted, not necessarily executed")
    print("2. The printer might queue all uploads and require manual start")
    print("3. Check the printer's display/UI for uploaded files")
    print("4. Try accessing http://" + printer_ip + " in a browser for a web interface")

if __name__ == '__main__':
    printer_ip = "192.168.48.102"
    
    # Try to read G-code from file
    gcode_content = None
    try:
        with open('test1_gcode.txt', 'r', encoding='utf-8') as f:
            lines = f.readlines()
            gcode_lines = [line for line in lines if line.strip() and not line.startswith('G-CODE') and not line.startswith('=')]
            gcode_content = ''.join(gcode_lines)
    except:
        pass
    
    test_clear_values(printer_ip, gcode_content)
