### Signature → SVG → G-code → Send to UUNA Printer

This repo includes a small local server that lets you draw a signature in the browser and then:
- export it as **SVG**
- convert it to **G-code** (A4 auto-fit)
- upload + execute it on the **UUNA Printer**

### Requirements

- **Python 3**
- Python packages:

```bash
pip install svgpathtools requests
```

### Run the local server

From the repo root (`D:\Data\UUNA Printer`):

```bash
python signature_printer_server.py --port 8010
```

Then open one of these pages:
- `http://localhost:8010/a4-example.html` (recommended: true A4 canvas)
- `http://localhost:8010/index.html` (demo UI)

### Use it

- Draw your signature
- Set **Printer IP** (example: `192.168.48.102`)
- Keep **Flip X** enabled if your output is mirrored right/left (toggle if needed)
- Keep **Flip Y** enabled if your output is upside down (toggle if needed)
- Click:
  - **Download G-code** (only converts)
  - **Send to printer** (converts + uploads + triggers execution)

### Notes / Troubleshooting

- Health check: `http://localhost:8010/api/health`
- The printer trigger uses **TCP port 9000** (same as `wireshark/send_gcode_example.py`).

