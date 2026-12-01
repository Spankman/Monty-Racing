"""Render the existing approved private ticket as a mobile-width PNG."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path

MASTER_SHA256 = '869edf57280ab071c42b7abee44c8fc9267ab71f793b9722787ead1a60076125'


def render_png(view, now):
    from PIL import Image, ImageDraw, ImageFont, PngImagePlugin
    from monty_operations import ticket

    source = Path(__file__).parent / 'assets' / 'Monty-Vision-Official-Master.jpeg'
    raw = source.read_bytes()
    if sha256(raw).hexdigest() != MASTER_SHA256:
        raise ValueError('Approved master artwork hash mismatch')
    with Image.open(BytesIO(raw)) as original:
        logo = original.convert('RGB')
        logo.thumbnail((680, 280), Image.Resampling.LANCZOS)

    width, margin = 960, 48
    normal = ImageFont.truetype('DejaVuSans.ttf', 30)
    bold = ImageFont.truetype('DejaVuSans-Bold.ttf', 32)
    body = []
    for line in ticket(view, now=now).splitlines():
        if line.startswith(('Limitations:', 'Quote ', 'LEGEND:')):
            continue
        font = bold if line.startswith(('MONTY', 'DAILY ROUGHIES', 'Daily best-bet', '**',
                                       'IN MONTY WE TRUST')) else normal
        color = '#715917' if font is bold else '#111111'
        words = line.replace('**', '').split()
        current = ''
        for word in words:
            trial = (current + ' ' + word).strip()
            if current and font.getlength(trial) > width - 2 * margin:
                body.append((current, font, color))
                current = word
            else:
                current = trial
        body.append((current, font, color))
    if len(body) > 450:
        raise ValueError('Private PNG exceeds mobile ticket bound')
    canvas = Image.new('RGB', (width, logo.height + 118 + 45 * len(body)), 'white')
    canvas.paste(logo, ((width - logo.width) // 2, margin))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0, 0, width, 8), fill='#b29446')
    y = logo.height + 78
    for line, font, color in body:
        draw.text((margin, y), line, font=font, fill=color)
        y += 45
    info = PngImagePlugin.PngInfo()
    info.add_text('Monty-master-sha256', MASTER_SHA256)
    output = BytesIO()
    canvas.save(output, format='PNG', pnginfo=info)
    return output.getvalue()
