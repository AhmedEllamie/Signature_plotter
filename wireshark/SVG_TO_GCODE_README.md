# SVG to G-code Converter

This script converts SVG files to G-code format compatible with the UUNA Printer, matching the format used in `test1_gcode.txt`.

**Features:**
- Automatically scales and centers SVG content to fit A4 paper (210mm x 297mm portrait orientation)
- Handles Y-axis inversion (SVG Y increases downward, printer may use upward)
- **Automatically detects disconnected path segments** and lifts pen between them
- Configurable margins, feedrates, and extrusion values

## Installation

Install the required dependency:

```bash
pip install svgpathtools
```

## Usage

### Basic Usage (A4 Auto-fit)

By default, the script automatically scales and centers your SVG to fit A4 paper:

```bash
python svg_to_gcode.py input.svg -o output.txt
```

The script will:
- Calculate SVG bounds from viewBox or paths
- Scale content to fit A4 paper (210mm x 297mm portrait) with 10mm margins
- Center content on the page
- Invert Y-axis if needed (SVG Y goes down, printer Y may go up)

### With Options

```bash
# Custom margin (default: 10mm)
python svg_to_gcode.py input.svg -o output.txt --margin 20

# Disable Y-axis inversion
python svg_to_gcode.py input.svg -o output.txt --no-invert-y

# Manual positioning (disable auto-fit)
python svg_to_gcode.py input.svg -o output.txt --no-auto-fit --x-offset 50 --y-offset 50 --scale 0.5

# Custom feedrates
python svg_to_gcode.py input.svg -o output.txt --rapid-feedrate 6000 --draw-feedrate 3000

# Custom extrusion values
python svg_to_gcode.py input.svg -o output.txt --pen-down-extrusion 8.0 --pen-up-extrusion 4.0
```

### Options

- `input_svg`: Input SVG file path (required)
- `-o, --output`: Output G-code file path (optional, prints to stdout if not specified)
- `--no-auto-fit`: Disable automatic A4 fitting (use manual offset/scale instead)
- `--margin`: Margin in mm on all sides for A4 auto-fit (default: 10mm)
- `--no-invert-y`: Do not invert Y axis (SVG Y increases downward by default)
- `--x-offset`: X coordinate offset in mm (default: auto-calculated for A4)
- `--y-offset`: Y coordinate offset in mm (default: auto-calculated for A4)
- `--scale`: Scale factor for coordinates (default: auto-calculated for A4)
- `--rapid-feedrate`: Feedrate for rapid moves G0 (default: 6000)
- `--draw-feedrate`: Feedrate for drawing moves G1 (default: 5000)
- `--pen-down-extrusion`: Extrusion value for pen down (default: 8.0)
- `--pen-up-extrusion`: Extrusion value for pen up (default: 4.0)
- `--samples`: Number of samples per path for curve approximation (default: 100)
- `--disconnection-threshold`: Distance threshold in mm for detecting disconnected segments (default: 5.0mm). If distance between consecutive points exceeds this, pen will automatically lift.

## Disconnection Detection

The script automatically detects disconnected path segments:

- **Between separate `<path>` elements**: Pen automatically lifts between different SVG path elements
- **Within a single path**: If a path has disconnected segments (e.g., multiple "M" moveto commands), the script detects large jumps (default: >5mm) and automatically:
  - Lifts the pen (G1 E4.0F6000)
  - Rapid moves to the new position (G0X...Y...F6000)
  - Lowers the pen (G1 E8.0F6000)

You can adjust the disconnection threshold:
```bash
python svg_to_gcode.py input.svg -o output.txt --disconnection-threshold 10.0
```

## G-code Format

The output G-code matches the format in `test1_gcode.txt`:

- Starts with `G21` (metric units) and `G90` (absolute positioning)
- Uses `G0` for rapid moves (pen up) with feedrate `F6000`
- Uses `G1 E8.0F6000` for pen down
- Uses `G1X...Y...F5000` for drawing moves (no spaces)
- Uses `G1 E4.0F6000` for pen up between paths or disconnected segments
- Ends with `M106`, `G0 Y500.0 F6000`, `M400`, `M107`

## Example

```bash
python svg_to_gcode.py my_drawing.svg -o output_gcode.txt
```

Then send to printer using `send_gcode_example.py`:

```python
from send_gcode_example import send_gcode_from_file
send_gcode_from_file("192.168.48.102", "output_gcode.txt")
```
