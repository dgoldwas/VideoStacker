"""Build the six-page Video Stacker sales sheet, in the style of the VideoTrimmer, WBFonts, WBMail, WBTunes and WBDAW sales sheets.

The screenshots are docs/screenshots/*.png (the README's), showing frames from Tears of Steel,
(CC) Blender Foundation | mango.blender.org, CC BY 3.0. Rebuild with: python docs/sales/build_sales_sheet.py
"""
from pathlib import Path
import io
import math
from PIL import Image, ImageOps
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
import pymupdf

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
QA = OUT / 'preview'
QA.mkdir(exist_ok=True)
for name, file in [('Regular', 'segoeui.ttf'), ('Bold', 'segoeuib.ttf'), ('Light', 'segoeuil.ttf')]:
    pdfmetrics.registerFont(TTFont(name, str(Path('C:/Windows/Fonts') / file)))
W, H = 1000, 700
# Warm Butter suite palette.
DARK = '#0D0F13'; WHITE = '#F2F4F8'; INK = '#14161A'; MUTED = '#A6AEBD'
BUTTER = '#F5C451'; PANEL = '#1A1C21'; GROUP = '#15171C'; RULE = '#2A2E36'; FRAME = '#4C525D'
ICON = ROOT / 'assets/VideoStacker-icon.png'
SHOTS = {k: Image.open(ROOT / 'docs/screenshots' / f'{k}.png').convert('RGB')
         for k in ['stack', 'stitch', 'light', 'progress', 'done', 'settings']}
# The finished state of the output panel (Sky accent): Create video again, with Play and Show in folder below.
SHOTS['done-panel'] = SHOTS['done'].crop((1380, 990, 1920, 1200))
NAMES = ['Stack', 'Stitch', 'Create', 'Look']
REPO_URL = 'https://github.com/dgoldwas/VideoStacker'
DOWNLOAD_URL = REPO_URL + '/releases/latest'
CREDIT = 'Footage: Tears of Steel, (CC) Blender Foundation | mango.blender.org, CC BY 3.0.'
PAGE_COUNT = 6
PDF_PATH = OUT / 'VideoStacker-Sales-Sheet.pdf'
pdf = canvas.Canvas(str(PDF_PATH), pagesize=(W, H), pageCompression=1)
pdf.setTitle('Video Stacker | Two videos, one MP4')
pdf.setAuthor('Warm Butter Design')
pdf.setSubject('Six-page product sales sheet: overview, four features and feature summary')


def rect(x, y, w, h, color, r=0):
    pdf.setFillColor(HexColor(color))
    if r: pdf.roundRect(x, H - y - h, w, h, r, fill=1, stroke=0)
    else: pdf.rect(x, H - y - h, w, h, fill=1, stroke=0)


def line(x, y, x2, y2, color, width=.7):
    pdf.setStrokeColor(HexColor(color)); pdf.setLineWidth(width)
    pdf.line(x, H - y, x2, H - y2)


def text(s, x, y, size=12, color=WHITE, font='Regular'):
    pdf.setFont(font, size); pdf.setFillColor(HexColor(color)); pdf.drawString(x, H - y - size, s)


def badge(label, x, y, diameter, accent):
    rect(x, y, diameter, diameter, accent, diameter / 2)
    pdf.setFont('Bold', 9); pdf.setFillColor(HexColor(INK))
    # Digits sit on the baseline with a cap height of about 0.7 em: center that box in the circle.
    pdf.drawCentredString(x + diameter / 2, H - y - diameter / 2 - 9 * .35, label)


def para(s, x, y, w, size=12, color=WHITE, font='Regular', leading=None):
    leading = leading or size * 1.5
    rows = []; row = ''
    for word in s.split():
        test = (row + ' ' + word).strip()
        if pdfmetrics.stringWidth(test, font, size) > w and row: rows.append(row); row = word
        else: row = test
    if row: rows.append(row)
    for i, row in enumerate(rows): text(row, x, y + i * leading, size, color, font)
    return y + len(rows) * leading


def shot(key, x, y, w, shadow=True, maxh=None):
    im = SHOTS[key]
    h = w * im.height / im.width
    if maxh and h > maxh:
        neww = w * maxh / h
        x += (w - neww) / 2
        w, h = neww, maxh
    if shadow: rect(x + 5, y + 7, w, h, '#050608', 5)
    rect(x - 1, y - 1, w + 2, h + 2, FRAME, 3)
    # JPEG keeps the PDF small; at this size the screenshots stay sharp.
    data = io.BytesIO(); im.save(data, 'JPEG', quality=92, subsampling=0); data.seek(0)
    pdf.drawImage(ImageReader(data), x, H - y - h, width=w, height=h)
    return x, h


def header(label):
    pdf.drawImage(str(ICON), 40, H - 62, width=30, height=30, mask='auto')
    text('Video Stacker', 75, 30, 22, WHITE, 'Bold')
    text('TWO VIDEOS, ONE MP4, FOR WINDOWS', 75 + pdfmetrics.stringWidth('Video Stacker', 'Bold', 22) + 26, 40, 8.6, MUTED, 'Bold')
    tw = pdfmetrics.stringWidth(label, 'Bold', 9)
    text(label, W - 44 - tw, 40, 9, MUTED, 'Bold')
    line(44, 75, 956, 75, RULE)


def footer(page, label):
    line(44, 662, 956, 662, RULE)
    text('VIDEO STACKER  /  PRODUCT OVERVIEW', 44, 676, 8, MUTED, 'Bold')
    text(label, 391, 676, 8, MUTED)
    text(f'{page:02d} / {PAGE_COUNT:02d}', 914, 675, 9, MUTED, 'Bold')


def backdrop():
    rect(0, 0, W, H, DARK)
    pdf.saveState()
    pdf.radialGradient(120, H + 40, 620, [HexColor('#2A2418'), HexColor(DARK)], extend=False)
    pdf.restoreState()
    pdf.saveState()
    pdf.radialGradient(W - 60, -60, 560, [HexColor('#171B24'), HexColor(DARK)], extend=False)
    pdf.restoreState()


def stacked_frames(x, y, w, h):
    """Faint pairs of frames, one above the other, behind the cover shots: the app's own stack icon, repeated."""
    rect(x, y, w, h, GROUP)
    pdf.saveState()
    p = pdf.beginPath(); p.rect(x, H - y - h, w, h); pdf.clipPath(p, stroke=0, fill=0)
    pdf.setStrokeColor(HexColor('#22252C')); pdf.setFillColor(HexColor('#1D2026')); pdf.setLineWidth(5)
    fx, fw, fh = x + 34, 128, 62
    for i in range(5):
        top = y + 12 + i * 152
        pdf.roundRect(fx, H - top - fh, fw, fh, 8, stroke=1, fill=0)
        pdf.roundRect(fx, H - top - 2 * fh - 14, fw, fh, 8, stroke=1, fill=0)
    pdf.restoreState()


# ---- 1. Cover --------------------------------------------------------------------------------------------------
backdrop()
stacked_frames(810, 76, 190, 474)
header('STACK IT. STITCH IT. DONE.')
text('STACK  /  STITCH  /  CREATE  /  LOOK', 44, 104, 9, BUTTER, 'Bold')
text('Two videos.', 44, 143, 49, WHITE, 'Light')
text('One MP4.', 44, 199, 49, WHITE, 'Bold')
text('Stacked or', 44, 266, 49, WHITE, 'Light')
text('back to back.', 44, 322, 49, BUTTER, 'Bold')
para('A simple Windows app that puts one video above another, or plays one straight after the other.',
     44, 406, 345, 16, WHITE, leading=24)
para('For reactions, side-by-side comparisons, a wide shot over a phone clip, or two takes joined into one file.',
     44, 497, 340, 11.5, MUTED)
shot('stack', 431, 130, 520, maxh=320)
shot('light', 566, 329, 370, maxh=210)
text('THE REAL APP, DARK OR LIGHT. FOOTAGE: TEARS OF STEEL, CC BY 3.0 BLENDER FOUNDATION.', 435, 555, 8.5, MUTED, 'Bold')
for i, name in enumerate(NAMES):
    x = 44 + i * 231
    rect(x, 585, 219, 59, PANEL, 4)
    text(f'0{i + 1}', x + 12, 592, 9, BUTTER, 'Bold')
    text(name, x + 12, 611, 12, WHITE, 'Bold')
    line(x + 12, 639, x + 205, 639, BUTTER if i == 0 else FRAME, 1.5)
footer(1, 'Free download. FFmpeg included. Windows 10 and 11.')
pdf.showPage()


def section(page, key, index, title, headline, sub, features, caption, ribbon, verb, inset=None):
    backdrop()
    header(f'0{index + 1}  /  {title.upper()}')
    text(f'0{index + 1}', 874, 92, 71, '#24272E', 'Light')
    text(title.upper(), 44, 99, 10, BUTTER, 'Bold')
    text(headline, 44, 122, 39, WHITE, 'Bold')
    para(sub, 44, 179, 802, 13, MUTED, leading=19)
    sx, sh = shot(key, 44, 234, 666, maxh=366)
    if inset:
        ikey, iw = inset
        im = SHOTS[ikey]; ih = iw * im.height / im.width
        shot(ikey, 44 + 666 - iw + 16, 234 + sh - ih + 12, iw)
    text(caption, 44, 613, 9, MUTED)
    x = 744; y = 234
    for n, (heading, body) in enumerate(features):
        badge(str(n + 1), x, y + 3, 21, BUTTER)
        text(heading, x + 32, y, 14.1, WHITE, 'Bold')
        end = para(body, x, y + 34, 210, 11.5, MUTED, leading=17)
        assert end <= 610, heading
        y = max(y + 117, end + 21)
    rect(44, 627, 912, 23, PANEL, 3)
    rect(44, 627, 3, 23, BUTTER)
    text(ribbon, 57, 631, 10.1, WHITE, 'Bold')
    footer(page, title + '  /  ' + verb)
    pdf.showPage()


section(2, 'stack', 0, 'Stack', 'Two videos, one frame.',
        'Video A sits above Video B and both play at once. A live drawing shows the layout, final size and length before you start.',
        [('Sized to match', 'Both videos are scaled to a similar size, centered, and separated by a black band.'),
         ('Pick the sound', 'Keep Video A\u2019s audio, Video B\u2019s, or a mix of both.'),
         ('Pick the length', 'The result takes either video\u2019s length. A shorter video ends in black; a longer one is cut.')],
        'Stack / a wide shot above a vertical phone clip, with the finished layout drawn on the right.',
        'SWAP IN ONE CLICK  /  Ctrl+E puts B on top. The save name follows Video A and never replaces an earlier result.', 'Combine')

section(3, 'stitch', 1, 'Stitch', 'One after the other.',
        'Video B plays straight after Video A, as one video. Pick the frame size, and each clip keeps its own shape.',
        [('Choose the frame', 'Use Video A\u2019s frame size, Video B\u2019s, or type in a custom width and height.'),
         ('Never stretched', 'A clip that doesn\u2019t fill the frame gets black bars instead of being squashed.'),
         ('Sound all the way', 'A clip without audio gets silence, so the joined video has one continuous track.')],
        'Stitch / the wide shot, then the vertical clip, in Video A\u2019s frame.',
        'DROP ANYWHERE  /  Drop two videos at once to fill both cards, or drop one onto the card you want.', 'Join')

section(4, 'progress', 2, 'Create', 'Press Create. Watch it go.',
        'Live progress in the panel and the status bar. Cancel at any time; unfinished output is discarded.',
        [('Best quality', 'H.264 and AAC in an MP4 that starts playing before it has fully downloaded.'),
         ('Or Faster', 'Uses compatible NVIDIA hardware when available and falls back to a faster software preset.'),
         ('Play or show it', 'When it\u2019s done, play the result or open its folder with the file selected.')],
        'Create / a stack at 62%, and the finished panel (Sky accent) with Play and Show in folder.',
        'KEYBOARD TOO  /  Ctrl+1 and Ctrl+2 open videos, Ctrl+Enter creates, Esc cancels, F1 opens Help.', 'Render',
        inset=('done-panel', 250))

section(5, 'light', 3, 'Look', 'At home on your desktop.',
        'System, light or dark, with seven accent colors. Glass panels sit over a backdrop tinted by your videos.',
        [('Theme and accent', 'Pick both in Edit \u2192 Preferences (Ctrl+,). Changes show the moment you click.'),
         ('Help at hand', 'The title bar shows both filenames. The gear opens Preferences. Press F1 for searchable offline Help.'),
         ('Know your clips', 'Each card shows a preview frame, the size, length, frame rate, and whether there is audio.')],
        'Look / the light theme, and the Preferences dialog in the dark theme.',
        'ALWAYS CURRENT  /  One installer, FFmpeg included, and updates from GitHub releases with a checksum check.', 'Style',
        inset=('settings', 250))

# ---- 6. Features and download ---------------------------------------------------------------------------------
backdrop()
header('AT A GLANCE  /  FEATURES & DOWNLOAD')
text('TWO VIDEOS, ONE MP4', 44, 99, 10, BUTTER, 'Bold')
text('Drop two videos. Press Create.', 44, 122, 39, WHITE, 'Bold')
para('MP4, MOV, MKV, AVI, WebM and more in; one H.264 MP4 out. Rotated phone videos are sized the way they display.',
     44, 179, 880, 13, MUTED, leading=19)
summary = [
    ('Stack', 'Video A above Video B, both playing at once, scaled to a similar size and centered.'),
    ('Stitch', 'Video A, then Video B, in A\u2019s frame size, B\u2019s, or a custom one, with no stretching.'),
    ('Audio and length', 'Keep A\u2019s sound, B\u2019s, or a mix; the result takes either video\u2019s length.'),
    ('Live layout drawing', 'See the finished layout, size and length before anything is made.'),
    ('Faster with NVIDIA', 'Use hardware encoding on supported NVIDIA cards.'),
    ('Safe to cancel', 'Cancel at any time; a canceled or failed run never leaves a partial file.'),
    ('Warm Butter look', 'Light, dark or system theme with seven accents, shared with VideoTrimmer and FrameGrabber.'),
    ('Free, and stays current', 'FFmpeg built in, with installed copies updating themselves from GitHub.'),
]
for i, (heading, body) in enumerate(summary):
    x = 44 + (i % 2) * 466; y = 222 + (i // 2) * 89
    rect(x, y, 446, 78, PANEL, 5)
    rect(x, y + 13, 3, 51, BUTTER, 1)
    text(heading, x + 17, y + 10, 14, WHITE, 'Bold')
    bottom = para(body, x + 17, y + 34, 411, 11, MUTED, leading=15)
    assert bottom <= y + 76, heading
rect(44, 591, 912, 59, '#3E3829', 4)
text('DOWNLOAD FOR WINDOWS', 60, 600, 9, BUTTER, 'Bold')
text('github.com/dgoldwas/VideoStacker', 60, 617, 16, WHITE, 'Bold')
pdf.linkURL(DOWNLOAD_URL, (60, H - 641, 420, H - 615), relative=0, thickness=0)
para('Free. A Setup.exe or a portable zip for 64-bit Windows 10 and 11, with FFmpeg included. ' + CREDIT,
     555, 600, 385, 10, MUTED, leading=14)
footer(6, 'Features & download  /  Video Stacker')
pdf.showPage()
pdf.save()

# Render every page for a visual check; the PDF's text stays selectable.
doc = pymupdf.open(PDF_PATH)
assert len(doc) == PAGE_COUNT
thumbs = []
for i, p in enumerate(doc):
    assert len(p.get_text()) > 300
    pix = p.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5), alpha=False)
    pix.save(QA / f'page-{i + 1}.png')
    thumbs.append(ImageOps.contain(Image.open(QA / f'page-{i + 1}.png').convert('RGB'), (700, 490)))
montage = Image.new('RGB', (1420, 10 + math.ceil(len(thumbs) / 2) * 500), '#697274')
for i, im in enumerate(thumbs): montage.paste(im, (10 + (i % 2) * 710, 10 + (i // 2) * 500))
montage.save(QA / 'all-pages.jpg', quality=95)
print(f'Created {len(doc)} pages: {PDF_PATH}')
