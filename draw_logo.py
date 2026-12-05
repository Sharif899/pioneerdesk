"""Draw the PioneerDesk logo (1024x1024 app icon) with PIL.

Trademark-safe by design: no Pi logo (no pi symbol), no Pi brand
colours (no purple, no gold). Deep teal + white + a coral accent.
Mark: a compass rose (Pioneers navigate, the desk guides) with a
coral pivot dot. Corners are transparent so the icon works on any
background.
"""
from PIL import Image, ImageDraw

SIZE = 1024
CX, CY = 512, 512

TEAL_TOP = (15, 118, 110)      # #0F766E
TEAL_BOTTOM = (11, 94, 87)     # #0B5E57
WHITE = (255, 255, 255, 255)
CORAL = (255, 107, 74, 255)    # #FF6B4A

# RGBA canvas, fully transparent to start.
img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))

# Teal gradient tile, masked to a rounded square.
tile = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
td = ImageDraw.Draw(tile)
for y in range(SIZE):
    t = y / (SIZE - 1)
    r = int(TEAL_TOP[0] + (TEAL_BOTTOM[0] - TEAL_TOP[0]) * t)
    g = int(TEAL_TOP[1] + (TEAL_BOTTOM[1] - TEAL_TOP[1]) * t)
    b = int(TEAL_TOP[2] + (TEAL_BOTTOM[2] - TEAL_TOP[2]) * t)
    td.line([(0, y), (SIZE, y)], fill=(r, g, b, 255))

mask = Image.new("L", (SIZE, SIZE), 0)
md = ImageDraw.Draw(mask)
md.rounded_rectangle([0, 0, SIZE - 1, SIZE - 1], radius=230, fill=255)
img.paste(tile, (0, 0), mask)

d = ImageDraw.Draw(img)

# Compass outer ring.
RING_R = 310
d.ellipse([CX - RING_R, CY - RING_R, CX + RING_R, CY + RING_R],
          outline=WHITE, width=26)

# Cardinal ticks just outside the ring (N is longer).
for (dx, dy, length, width) in [
        (0, -1, 52, 22),   # N
        (1, 0, 40, 20),    # E
        (0, 1, 40, 20),    # S
        (-1, 0, 40, 20),   # W
]:
    x0 = CX + dx * (RING_R + 14)
    y0 = CY + dy * (RING_R + 14)
    x1 = CX + dx * (RING_R + 14 + length)
    y1 = CY + dy * (RING_R + 14 + length)
    d.line([(x0, y0), (x1, y1)], fill=WHITE, width=width)

# Compass star (4-point), tips clear of the ring.
TIP = 280
NOTCH = 48
star = [
    (CX, CY - TIP),
    (CX + NOTCH, CY - NOTCH),
    (CX + TIP, CY),
    (CX + NOTCH, CY + NOTCH),
    (CX, CY + TIP),
    (CX - NOTCH, CY + NOTCH),
    (CX - TIP, CY),
    (CX - NOTCH, CY - NOTCH),
]
d.polygon(star, fill=WHITE)

# Coral pivot dot with a thin white ring.
d.ellipse([CX - 52, CY - 52, CX + 52, CY + 52], outline=WHITE, width=8)
d.ellipse([CX - 42, CY - 42, CX + 42, CY + 42], fill=CORAL)

img.save("/home/hatch/workspace/pioneerdesk/logo-1024.png")
print("saved logo-1024.png", img.size, img.mode)
