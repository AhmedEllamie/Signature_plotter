#!/usr/bin/env python3
"""
Convert SVG files to G-code format compatible with UUNA Printer
Uses svg2paths library to extract paths from SVG and converts them to G-code
Format matches test1_gcode.txt
"""
import sys
import os
import math
from svgpathtools import svg2paths
import argparse
from xml.etree import ElementTree as ET

def format_coordinate(value, precision=3):
    """Format coordinate to specified precision"""
    return "{:.{}f}".format(value, precision)

def _parse_svg_number(value, default=None):
    """
    Parse numeric SVG attributes that may include basic units like 'px' or 'mm'.
    Returns float or default if parsing fails.
    """
    if value is None:
        return default
    try:
        s = str(value).strip()
        # Common units we see in simple SVG exports
        for unit in ('px', 'mm', 'cm', 'in', 'pt', 'pc'):
            if s.endswith(unit):
                s = s[:-len(unit)].strip()
                break
        return float(s)
    except:
        return default

class _ParametricPath:
    """
    Minimal path-like wrapper that provides .point(t) -> complex,
    compatible with the subset of svgpathtools.Path we use in this script.
    """
    def __init__(self, point_fn):
        self._point_fn = point_fn

    def point(self, t):
        return self._point_fn(t)

def _extract_circle_paths(svg_file):
    """
    Extract <circle> elements and convert them into parametric paths.
    This is a fallback for SVGs that contain circles (e.g. signature_pad dots)
    but no <path> elements.
    """
    circle_paths = []
    try:
        tree = ET.parse(svg_file)
        root = tree.getroot()

        for elem in root.iter():
            if not str(elem.tag).endswith('circle'):
                continue

            cx = _parse_svg_number(elem.get('cx'), 0.0)
            cy = _parse_svg_number(elem.get('cy'), 0.0)
            r = _parse_svg_number(elem.get('r'), 0.0)

            if r is None or r <= 0:
                continue

            def _make_point_fn(cx0, cy0, r0):
                def _point(t):
                    a = 2.0 * math.pi * float(t)
                    return complex(cx0 + (r0 * math.cos(a)), cy0 + (r0 * math.sin(a)))
                return _point

            circle_paths.append(_ParametricPath(_make_point_fn(cx, cy, r)))
    except:
        # Fallback is best-effort; ignore parsing errors here.
        pass

    return circle_paths

def get_svg_bounds(svg_file):
    """
    Get the bounding box of the SVG from viewBox or by calculating from paths
    
    Returns:
        tuple: (min_x, min_y, max_x, max_y, svg_width, svg_height)
    """
    try:
        # First try to get viewBox from SVG
        tree = ET.parse(svg_file)
        root = tree.getroot()
        
        viewbox = root.get('viewBox')
        if viewbox:
            parts = viewbox.split()
            if len(parts) == 4:
                min_x = float(parts[0])
                min_y = float(parts[1])
                svg_width = float(parts[2])
                svg_height = float(parts[3])
                max_x = min_x + svg_width
                max_y = min_y + svg_height
                return (min_x, min_y, max_x, max_y, svg_width, svg_height)
        
        # Try width/height attributes
        width_attr = root.get('width')
        height_attr = root.get('height')
        if width_attr and height_attr:
            # Remove 'px' or 'mm' if present
            width_attr = width_attr.replace('px', '').replace('mm', '').strip()
            height_attr = height_attr.replace('px', '').replace('mm', '').strip()
            try:
                svg_width = float(width_attr)
                svg_height = float(height_attr)
                return (0, 0, svg_width, svg_height, svg_width, svg_height)
            except:
                pass
    except:
        pass
    
    # Fallback: calculate bounds from paths
    try:
        paths, _ = svg2paths(svg_file)
        if not paths:
            return (0, 0, 210, 297, 210, 297)  # Default A4 size
        
        # Calculate bounding box from all paths
        min_x = float('inf')
        min_y = float('inf')
        max_x = float('-inf')
        max_y = float('-inf')
        
        for path in paths:
            bbox = path.bbox()
            min_x = min(min_x, bbox[0])
            min_y = min(min_y, bbox[1])
            max_x = max(max_x, bbox[2])
            max_y = max(max_y, bbox[3])
        
        svg_width = max_x - min_x
        svg_height = max_y - min_y
        
        return (min_x, min_y, max_x, max_y, svg_width, svg_height)
    except:
        return (0, 0, 210, 297, 210, 297)  # Default A4 size

def calculate_a4_fit(svg_bounds, margin_mm=10, invert_y=True):
    """
    Calculate scale and offset to fit SVG content on A4 paper in portrait orientation
    
    Args:
        svg_bounds: Tuple (min_x, min_y, max_x, max_y, svg_width, svg_height)
        margin_mm: Margin in mm on all sides (default: 10mm)
        invert_y: If True, invert Y axis (SVG Y increases downward, printer Y may increase upward)
    
    Returns:
        tuple: (scale, x_offset, y_offset)
    """
    A4_WIDTH = 210.0   # mm - A4 width in portrait
    A4_HEIGHT = 297.0  # mm - A4 height in portrait
    
    min_x, min_y, max_x, max_y, svg_width, svg_height = svg_bounds
    
    # Calculate available drawing area (A4 - margins)
    available_width = A4_WIDTH - (2 * margin_mm)
    available_height = A4_HEIGHT - (2 * margin_mm)
    
    # Calculate scale to fit both dimensions
    scale_x = available_width / svg_width if svg_width > 0 else 1.0
    scale_y = available_height / svg_height if svg_height > 0 else 1.0
    scale = min(scale_x, scale_y)  # Use smaller scale to fit both dimensions
    
    # Calculate scaled dimensions
    scaled_width = svg_width * scale
    scaled_height = svg_height * scale
    
    # Center on A4 paper
    x_offset = margin_mm + (available_width - scaled_width) / 2 - (min_x * scale)
    # Calculate Y offset normally (we'll handle inversion during point conversion)
    y_offset = margin_mm + (available_height - scaled_height) / 2 - (min_y * scale)
    
    return (scale, x_offset, y_offset)

def path_to_gcode(path, x_offset=0, y_offset=0, scale=1.0, 
                  rapid_feedrate=6000, draw_feedrate=5000,
                  pen_down_extrusion=8.0, pen_up_extrusion=4.0):
    """
    Convert an SVG path to G-code commands
    
    Args:
        path: SVG path object from svg2paths
        x_offset: X coordinate offset (mm)
        y_offset: Y coordinate offset (mm)
        scale: Scale factor for coordinates
        rapid_feedrate: Feedrate for rapid moves (G0)
        draw_feedrate: Feedrate for drawing moves (G1)
        pen_down_extrusion: Extrusion value for pen down (G1 E value)
        pen_up_extrusion: Extrusion value for pen up (G1 E value)
    
    Returns:
        List of G-code command strings
    """
    gcode_commands = []
    
    # Sample the path into line segments
    # You can adjust the number of samples for smoother curves
    num_samples = 100
    prev_point = None
    
    for i in range(num_samples + 1):
        t = i / num_samples
        try:
            point = path.point(t)
            x = (point.real * scale) + x_offset
            y = (point.imag * scale) + y_offset
            
            # Invert Y axis (SVG Y increases downward, but printer might be different)
            # Adjust based on your printer coordinate system
            # y = -y  # Uncomment if needed
            
            if prev_point is None:
                # First point - rapid move to position, then pen down
                gcode_commands.append("G0X{}Y{}F{}".format(
                    format_coordinate(x),
                    format_coordinate(y),
                    rapid_feedrate
                ))
                gcode_commands.append("G1 E{}F{}".format(
                    format_coordinate(pen_down_extrusion),
                    rapid_feedrate
                ))
            else:
                # Subsequent points - draw move
                gcode_commands.append("G1X{}Y{}F{}".format(
                    format_coordinate(x),
                    format_coordinate(y),
                    draw_feedrate
                ))
            
            prev_point = (x, y)
        except:
            # Skip invalid points
            continue
    
    return gcode_commands

def svg_to_gcode(svg_file, output_file=None, x_offset=None, y_offset=None, scale=None,
                 rapid_feedrate=6000, draw_feedrate=6000,
                 pen_down_extrusion=8.0, pen_up_extrusion=4.0,
                 samples_per_path=100, auto_fit_a4=True, margin_mm=10, invert_y=True,
                 disconnection_threshold=5.0, invert_x=False, connect_paths_threshold=0.5,
                 target_step_mm=0.8, min_samples=20, max_samples=300,
                 min_point_distance=0.1, raise_on_error=False):
    """
    Convert an SVG file to G-code
    
    Args:
        svg_file: Path to input SVG file
        output_file: Path to output G-code file (if None, prints to stdout)
        x_offset: X coordinate offset (mm). If None and auto_fit_a4=True, calculated automatically
        y_offset: Y coordinate offset (mm). If None and auto_fit_a4=True, calculated automatically
        scale: Scale factor for coordinates. If None and auto_fit_a4=True, calculated automatically
        rapid_feedrate: Feedrate for rapid moves (G0)
        draw_feedrate: Feedrate for drawing moves (G1)
        pen_down_extrusion: Extrusion value for pen down (G1 E value)
        pen_up_extrusion: Extrusion value for pen up (G1 E value)
        samples_per_path: Number of samples for curve approximation
        auto_fit_a4: If True, automatically scale and center to fit A4 paper (210x297mm portrait)
        margin_mm: Margin in mm on all sides when auto_fit_a4=True (default: 10mm)
        invert_y: If True, invert Y axis for auto_fit_a4 (SVG Y increases downward)
        invert_x: If True, invert X axis for auto_fit_a4 (mirror horizontally)
        disconnection_threshold: Distance threshold in mm for detecting disconnected segments 
                                 within a path (default: 5.0mm)
        connect_paths_threshold: If the next path starts within this distance (mm) from the
                                 previous path end, keep the pen down and continue (default: 0.5mm)
        target_step_mm: Target distance between points when sampling paths (mm). Higher values
                        reduce points (default: 0.8mm)
        min_samples: Minimum samples per path when using length-based sampling (default: 20)
        max_samples: Maximum samples per path when using length-based sampling (default: 300)
        min_point_distance: Skip points closer than this distance (mm) to the previous point
                            (default: 0.1mm)
        raise_on_error: If True, raise exceptions instead of printing and returning None
    
    Returns:
        G-code string
    """
    try:
        # Load SVG paths
        paths, attributes = svg2paths(svg_file)
        
        circle_paths = _extract_circle_paths(svg_file)

        if not paths and not circle_paths:
            print("Warning: No paths found in SVG file", file=sys.stderr)
            return None
        if not paths and circle_paths:
            print("Warning: No <path> elements found; using <circle> fallback ({} circle(s))".format(len(circle_paths)), file=sys.stderr)
            paths = circle_paths
        
        # Calculate scale and offset for A4 paper if auto_fit is enabled
        if auto_fit_a4 and (scale is None or x_offset is None or y_offset is None):
            svg_bounds = get_svg_bounds(svg_file)
            calc_scale, calc_x_offset, calc_y_offset = calculate_a4_fit(svg_bounds, margin_mm, invert_y)
            
            if scale is None:
                scale = calc_scale
            if x_offset is None:
                x_offset = calc_x_offset
            if y_offset is None:
                y_offset = calc_y_offset
            
            print("A4 Auto-fit calculation:", file=sys.stderr)
            print("  SVG bounds: {} (width: {:.2f}, height: {:.2f})".format(
                svg_bounds[:4], svg_bounds[4], svg_bounds[5]), file=sys.stderr)
            print("  Scale: {:.4f}".format(scale), file=sys.stderr)
            print("  Offset: X={:.2f}mm, Y={:.2f}mm".format(x_offset, y_offset), file=sys.stderr)
            print("  Invert axes: X={}, Y={}".format(bool(invert_x), bool(invert_y)), file=sys.stderr)
        elif scale is None:
            scale = 1.0
        elif x_offset is None:
            x_offset = 0.0
        elif y_offset is None:
            y_offset = 0.0
        
        def _transform_point(point):
            x_scaled_offset = (point.real * scale) + x_offset
            y_scaled_offset = (point.imag * scale) + y_offset

            if auto_fit_a4 and invert_x:
                # X inversion (mirror): SVG X increases left->right, printer might be right->left
                # x_printer = A4_WIDTH - x_positioned_normally
                A4_WIDTH = 210.0
                x = A4_WIDTH - x_scaled_offset
            else:
                x = x_scaled_offset

            if auto_fit_a4 and invert_y:
                # Y inversion: SVG Y increases downward, printer Y increases upward
                # y_printer = A4_HEIGHT - y_positioned_normally
                A4_HEIGHT = 297.0
                y = A4_HEIGHT - y_scaled_offset
            else:
                y = y_scaled_offset

            return x, y
        
        gcode_lines = []
        
        # G-code header
        gcode_lines.append("G21")  # Metric units
        gcode_lines.append("G90")  # Absolute positioning
        gcode_lines.append("G1 E{}F{}".format(
            format_coordinate(0.0),
            rapid_feedrate
        ))
        
        # Process each path
        first_path = True
        last_path_end = None
        pen_is_down = False
        total_paths = len(paths)
        
        for path_idx, path in enumerate(paths):
            # Decide whether to keep pen down between paths if they connect
            if not first_path:
                prev_point = None
                if pen_is_down and last_path_end is not None:
                    try:
                        start_point = path.point(0)
                        start_x, start_y = _transform_point(start_point)
                        dx = abs(start_x - last_path_end[0])
                        dy = abs(start_y - last_path_end[1])
                        distance = (dx * dx + dy * dy) ** 0.5

                        if connect_paths_threshold is not None and distance <= connect_paths_threshold:
                            # Keep pen down and continue from last point
                            prev_point = last_path_end
                        else:
                            # Lift pen before moving to new path
                            gcode_lines.append("G1 E{}F{}".format(
                                format_coordinate(pen_up_extrusion),
                                rapid_feedrate
                            ))
                            pen_is_down = False
                    except:
                        # If we can't compute the start point, do a safe pen up
                        gcode_lines.append("G1 E{}F{}".format(
                            format_coordinate(pen_up_extrusion),
                            rapid_feedrate
                        ))
                        pen_is_down = False
                else:
                    prev_point = None
            else:
                first_path = False
            prev_point = None
            
            # Determine samples based on path length when possible
            current_samples = samples_per_path
            try:
                path_length = path.length()
                if target_step_mm is not None and target_step_mm > 0:
                    current_samples = int(path_length / target_step_mm)
                    current_samples = max(min_samples, min(max_samples, current_samples))
            except Exception:
                current_samples = samples_per_path

            # Sample the path
            for i in range(current_samples + 1):
                t = i / current_samples
                try:
                    point = path.point(t)
                    x, y = _transform_point(point)
                    
                    if prev_point is None:
                        # First point of path - rapid move, then pen down
                        gcode_lines.append("G0X{}Y{}F{}".format(
                            format_coordinate(x),
                            format_coordinate(y),
                            rapid_feedrate
                        ))
                        gcode_lines.append("G1 E{}F{}".format(
                            format_coordinate(pen_down_extrusion),
                            rapid_feedrate
                        ))
                        prev_point = (x, y)
                        pen_is_down = True
                    else:
                        # Skip very small moves to reduce command count
                        if min_point_distance is not None:
                            dx_small = abs(x - prev_point[0])
                            dy_small = abs(y - prev_point[1])
                            if (dx_small * dx_small + dy_small * dy_small) ** 0.5 < min_point_distance:
                                continue

                        # Check distance to detect disconnections
                        dx = abs(x - prev_point[0])
                        dy = abs(y - prev_point[1])
                        distance = (dx * dx + dy * dy) ** 0.5
                        
                        if dx > 0.001 or dy > 0.001:  # Small threshold to avoid duplicate moves
                            # Check if this is a large jump (disconnection within path)
                            if distance > disconnection_threshold:
                                # Large jump detected - this is a disconnected segment
                                # Lift pen, rapid move to new position, then pen down
                                if pen_is_down:
                                    gcode_lines.append("G1 E{}F{}".format(
                                        format_coordinate(pen_up_extrusion),
                                        rapid_feedrate
                                    ))
                                    pen_is_down = False
                                
                                # Rapid move to new position
                                gcode_lines.append("G0X{}Y{}F{}".format(
                                    format_coordinate(x),
                                    format_coordinate(y),
                                    rapid_feedrate
                                ))
                                
                                # Pen down at new position
                                gcode_lines.append("G1 E{}F{}".format(
                                    format_coordinate(pen_down_extrusion),
                                    rapid_feedrate
                                ))
                                pen_is_down = True
                            else:
                                # Normal continuous path segment
                                if not pen_is_down:
                                    # Pen should be down for continuous segments
                                    gcode_lines.append("G1 E{}F{}".format(
                                        format_coordinate(pen_down_extrusion),
                                        rapid_feedrate
                                    ))
                                    pen_is_down = True
                                
                                gcode_lines.append("G1X{}Y{}F{}".format(
                                    format_coordinate(x),
                                    format_coordinate(y),
                                    draw_feedrate
                                ))
                            
                            # Update previous point after processing (both disconnection and normal moves)
                            prev_point = (x, y)
                except Exception as e:
                    # Skip invalid points
                    continue
            
            # Track end point for potential path-connection logic
            if prev_point is not None:
                last_path_end = prev_point

            # Pen up after the final path only
            if pen_is_down and path_idx == total_paths - 1:
                gcode_lines.append("G1 E{}F{}".format(
                    format_coordinate(pen_up_extrusion),
                    rapid_feedrate
                ))
                pen_is_down = False
        
        # G-code footer (matching test1_gcode.txt format)
        gcode_lines.append("G1 E{}F{}".format(
            format_coordinate(0.0),
            rapid_feedrate
        ))
        gcode_lines.append("G0 X215.0F{}".format(rapid_feedrate))
        gcode_lines.append("M106")
        gcode_lines.append("G0 Y500.0 F{}".format(rapid_feedrate))
        gcode_lines.append("M400")
        gcode_lines.append("M107")
        
        gcode_content = "\n".join(gcode_lines)
        
        # Write to file or print
        if output_file:
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(gcode_content)
            print("G-code written to: {}".format(output_file))
        else:
            print(gcode_content)
        
        return gcode_content
        
    except Exception as e:
        if raise_on_error:
            raise
        print("Error converting SVG to G-code: {}".format(e), file=sys.stderr)
        import traceback
        traceback.print_exc()
        return None

def main():
    parser = argparse.ArgumentParser(
        description="Convert SVG files to G-code for UUNA Printer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic conversion
  python svg_to_gcode.py input.svg -o output.txt
  
  # With offset and scale
  python svg_to_gcode.py input.svg -o output.txt --x-offset 100 --y-offset 100 --scale 0.5
  
  # Custom feedrates and extrusion
  python svg_to_gcode.py input.svg -o output.txt --rapid-feedrate 6000 --draw-feedrate 3000
        """
    )
    
    parser.add_argument('input_svg', help='Input SVG file path')
    parser.add_argument('-o', '--output', dest='output_file', help='Output G-code file (if not specified, prints to stdout)')
    parser.add_argument('--x-offset', type=float, default=None, help='X coordinate offset in mm (default: auto-calculated for A4)')
    parser.add_argument('--y-offset', type=float, default=None, help='Y coordinate offset in mm (default: auto-calculated for A4)')
    parser.add_argument('--scale', type=float, default=None, help='Scale factor for coordinates (default: auto-calculated for A4)')
    parser.add_argument('--no-auto-fit', dest='auto_fit_a4', action='store_false', default=True, help='Disable automatic A4 fitting (use manual offset/scale)')
    parser.add_argument('--margin', type=float, default=10.0, help='Margin in mm on all sides for A4 auto-fit (default: 10mm)')
    parser.add_argument('--no-invert-y', dest='invert_y', action='store_false', default=True, help='Do not invert Y axis (SVG Y increases downward by default)')
    parser.add_argument('--invert-x', dest='invert_x', action='store_true', default=False, help='Invert X axis (mirror horizontally) when auto-fit A4 is enabled')
    parser.add_argument('--rapid-feedrate', type=int, default=6000, help='Feedrate for rapid moves G0 (default: 6000)')
    parser.add_argument('--draw-feedrate', type=int, default=5000, help='Feedrate for drawing moves G1 (default: 5000)')
    parser.add_argument('--pen-down-extrusion', type=float, default=8.0, help='Extrusion value for pen down (default: 8.0)')
    parser.add_argument('--pen-up-extrusion', type=float, default=4.0, help='Extrusion value for pen up (default: 4.0)')
    parser.add_argument('--samples', type=int, default=100, help='Number of samples per path for curve approximation (default: 100)')
    parser.add_argument('--disconnection-threshold', type=float, default=5.0, help='Distance threshold in mm for detecting disconnected segments within a path (default: 5.0mm). If distance between consecutive points exceeds this, pen will lift.')
    parser.add_argument('--connect-paths-threshold', type=float, default=0.5, help='If the next path starts within this distance (mm), keep pen down and continue (default: 0.5mm). Set to 0 to disable.')
    parser.add_argument('--target-step-mm', type=float, default=0.8, help='Target distance between sampled points in mm (default: 0.8). Higher values reduce points.')
    parser.add_argument('--min-samples', type=int, default=20, help='Minimum samples per path when using length-based sampling (default: 20).')
    parser.add_argument('--max-samples', type=int, default=300, help='Maximum samples per path when using length-based sampling (default: 300).')
    parser.add_argument('--min-point-distance', type=float, default=0.1, help='Skip points closer than this distance in mm (default: 0.1).')
    
    args = parser.parse_args()
    
    if not os.path.exists(args.input_svg):
        print("Error: Input SVG file not found: {}".format(args.input_svg), file=sys.stderr)
        sys.exit(1)
    
    svg_to_gcode(
        svg_file=args.input_svg,
        output_file=args.output_file,
        x_offset=args.x_offset,
        y_offset=args.y_offset,
        scale=args.scale,
        auto_fit_a4=args.auto_fit_a4,
        margin_mm=args.margin,
        invert_y=args.invert_y,
        invert_x=args.invert_x,
        rapid_feedrate=args.rapid_feedrate,
        draw_feedrate=args.draw_feedrate,
        pen_down_extrusion=args.pen_down_extrusion,
        pen_up_extrusion=args.pen_up_extrusion,
        samples_per_path=args.samples,
        disconnection_threshold=args.disconnection_threshold,
        connect_paths_threshold=args.connect_paths_threshold,
        target_step_mm=args.target_step_mm,
        min_samples=args.min_samples,
        max_samples=args.max_samples,
        min_point_distance=args.min_point_distance
    )

if __name__ == '__main__':
    main()
