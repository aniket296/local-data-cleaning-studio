"""Programmatically generate a multi-resolution Windows .ico asset for the studio.

Draws a Deep Slate-Cobalt (#0D131F) rounded badge containing a crisp spreadsheet grid
with Crisp Mint (#2DD4BF) & Vivid Tangerine (#FB923C) accents and a validation checkmark badge.
"""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw

BG_COLOR = (13, 19, 31, 255)        # #0D131F Deep Slate-Cobalt
PANEL_COLOR = (22, 32, 51, 255)     # #162033 Elevated Panel
BORDER_COLOR = (40, 56, 86, 255)    # #283856 Structural Border
MINT_COLOR = (45, 212, 191, 255)    # #2DD4BF Crisp Mint
TANGERINE_COLOR = (251, 146, 60, 255)  # #FB923C Vivid Tangerine
SKY_COLOR = (56, 189, 248, 255)     # #38BDF8 Sky-Blue
WHITE_COLOR = (248, 250, 252, 255)  # #F8FAFC Primary Text


def render_icon_frame(size: int) -> Image.Image:
    """Render a high-contrast spreadsheet + validation checkmark icon at `size x size`."""
    scale = 4 if size < 64 else 2
    canvas_size = size * scale
    img = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    pad = int(canvas_size * 0.05)
    radius = int(canvas_size * 0.20)
    border_w = max(2, int(canvas_size * 0.03))

    # Rounded dark slate-cobalt outer container
    draw.rounded_rectangle(
        [pad, pad, canvas_size - pad, canvas_size - pad],
        radius=radius,
        fill=BG_COLOR,
        outline=BORDER_COLOR,
        width=border_w,
    )

    # Inner spreadsheet sheet card
    grid_left = int(canvas_size * 0.16)
    grid_top = int(canvas_size * 0.17)
    grid_right = int(canvas_size * 0.78)
    grid_bottom = int(canvas_size * 0.78)
    card_radius = int(canvas_size * 0.06)
    draw.rounded_rectangle(
        [grid_left, grid_top, grid_right, grid_bottom],
        radius=card_radius,
        fill=PANEL_COLOR,
        outline=SKY_COLOR,
        width=max(2, int(canvas_size * 0.02)),
    )

    # Header bar of spreadsheet
    header_h = int((grid_bottom - grid_top) * 0.26)
    draw.rounded_rectangle(
        [grid_left, grid_top, grid_right, grid_top + header_h],
        radius=card_radius,
        fill=MINT_COLOR,
    )
    # Square off bottom of header bar
    draw.rectangle(
        [grid_left, grid_top + header_h // 2, grid_right, grid_top + header_h],
        fill=MINT_COLOR,
    )

    # Grid lines inside spreadsheet
    line_w = max(2, int(canvas_size * 0.016))
    col_count = 3
    row_count = 3
    body_top = grid_top + header_h
    body_h = grid_bottom - body_top
    grid_w = grid_right - grid_left

    for c in range(1, col_count):
        x = grid_left + int(grid_w * c / col_count)
        draw.line([(x, body_top), (x, grid_bottom)], fill=BORDER_COLOR, width=line_w)

    for r in range(1, row_count):
        y = body_top + int(body_h * r / row_count)
        draw.line([(grid_left, y), (grid_right, y)], fill=BORDER_COLOR, width=line_w)

    # Subtle data-cell highlight bars (tangerine anomaly + sky-blue cell)
    cell_pad = int(canvas_size * 0.028)
    col_w = grid_w // col_count
    row_h = body_h // row_count

    # Highlight cell (row 0, col 1) in Vivid Tangerine
    draw.rounded_rectangle(
        [
            grid_left + col_w + cell_pad,
            body_top + cell_pad,
            grid_left + 2 * col_w - cell_pad,
            body_top + row_h - cell_pad,
        ],
        radius=max(1, int(canvas_size * 0.015)),
        fill=TANGERINE_COLOR,
    )

    # Highlight cell (row 1, col 0) in Sky-Blue
    draw.rounded_rectangle(
        [
            grid_left + cell_pad,
            body_top + row_h + cell_pad,
            grid_left + col_w - cell_pad,
            body_top + 2 * row_h - cell_pad,
        ],
        radius=max(1, int(canvas_size * 0.015)),
        fill=SKY_COLOR,
    )

    # Circular validation checkmark badge in bottom-right corner
    badge_r = int(canvas_size * 0.21)
    badge_cx = int(canvas_size * 0.74)
    badge_cy = int(canvas_size * 0.74)
    ring_w = max(2, int(canvas_size * 0.032))

    # Dark halo behind badge for separation
    draw.ellipse(
        [
            badge_cx - badge_r - ring_w,
            badge_cy - badge_r - ring_w,
            badge_cx + badge_r + ring_w,
            badge_cy + badge_r + ring_w,
        ],
        fill=BG_COLOR,
    )
    draw.ellipse(
        [
            badge_cx - badge_r,
            badge_cy - badge_r,
            badge_cx + badge_r,
            badge_cy + badge_r,
        ],
        fill=MINT_COLOR,
    )

    # Crisp checkmark inside badge
    check_w = max(3, int(canvas_size * 0.048))
    p1 = (badge_cx - int(badge_r * 0.44), badge_cy + int(badge_r * 0.02))
    p2 = (badge_cx - int(badge_r * 0.10), badge_cy + int(badge_r * 0.36))
    p3 = (badge_cx + int(badge_r * 0.46), badge_cy - int(badge_r * 0.32))
    draw.line([p1, p2, p3], fill=BG_COLOR, width=check_w, joint="curve")

    return img.resize((size, size), Image.Resampling.LANCZOS)


def generate_icon(output_path: Path | None = None) -> Path:
    """Generate multi-resolution .ico file at assets/app_icon.ico."""
    if output_path is None:
        project_root = Path(__file__).resolve().parent.parent
        output_path = project_root / "assets" / "app_icon.ico"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    sizes = [16, 32, 48, 256]
    base_img = render_icon_frame(256)
    base_img.save(
        output_path,
        format="ICO",
        sizes=[(s, s) for s in sizes],
    )
    return output_path


if __name__ == "__main__":
    dest = generate_icon()
    print(f"Generated icon: {dest} ({dest.stat().st_size} bytes)")
