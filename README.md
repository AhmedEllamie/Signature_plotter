# UUNA Printer - Signature to G-code Converter

A local web server that lets you draw signatures in the browser and print them on a UUNA 3D printer using G-code.

## Features

- **Web-based signature pad** - Draw signatures directly in your browser
- **SVG to G-code conversion** - Automatically converts signatures to printer-compatible G-code
- **A4 auto-fit** - Scales and centers signatures to fit A4 paper (210mm x 297mm)
- **Direct printer upload** - Uploads G-code and triggers execution on the UUNA printer

## Requirements

- **Python 3.7+**
- Python packages:
  ```bash
  pip install svgpathtools requests
  ```

## Quick Start

1. **Install dependencies:**
   ```bash
   pip install svgpathtools requests
   ```

2. **Run the server:**
   ```bash
   python signature_printer_server.py --port 8000
   ```

3. **Open in browser:**
   - Main UI: `http://localhost:8000/index.html`
   - A4 Example: `http://localhost:8000/a4-example.html` (recommended)

4. **Use it:**
   - Draw your signature
   - Enter printer IP (e.g., `192.168.48.102`)
   - Adjust Flip X/Y if needed
   - Click **"Send to printer"** to convert, upload, and execute

## Project Structure

```
.
├── signature_printer_server.py    # Main server (serves UI + API)
├── wireshark/
│   ├── svg_to_gcode.py           # SVG → G-code converter
│   ├── send_gcode_example.py     # Printer upload/trigger
│   └── *.md                      # Documentation
├── signaturepad/                  # Signature Pad library (UI)
└── SIGNATURE_TO_PRINTER.md       # Detailed usage guide
```

## API Endpoints

- `GET /api/health` - Server health check
- `POST /api/convert` - Convert SVG to G-code (returns G-code text)
- `POST /api/print` - Convert SVG, upload to printer, and trigger execution

## How It Works

1. User draws signature in browser (Signature Pad library)
2. Browser sends SVG to `/api/print` endpoint
3. Server converts SVG to G-code using `svg_to_gcode.py`
4. Server uploads G-code to printer via HTTP POST to `http://<printer-ip>/upload`
5. Server sends TCP trigger command to port 9000 to execute the G-code

## Configuration

The server uses these default settings (configurable via API options):

- **A4 Paper**: 210mm × 297mm (portrait)
- **Margin**: 10mm on all sides
- **Feedrates**: Rapid 6000, Draw 5000
- **TCP Port**: 9000 (for trigger command)
- **File Number**: 10 (printer file slot)

## License

This project includes the [Signature Pad](https://github.com/szimek/signature_pad) library (MIT License) in the `signaturepad/` directory.
