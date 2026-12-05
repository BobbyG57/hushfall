#!/usr/bin/env python3
"""Keep a pass picture for the journal: PNG in, a smaller JPEG in docs/whisker/passes/ out."""
import sys
from PIL import Image
src, name = sys.argv[1], sys.argv[2]
im = Image.open(src).convert('RGB')
w = int(sys.argv[3]) if len(sys.argv) > 3 else 1440
if im.width > w:
    im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
out = f'docs/whisker/passes/{name}.jpg'
im.save(out, quality=84, optimize=True, progressive=True)
print(out)
