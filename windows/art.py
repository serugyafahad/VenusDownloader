from pathlib import Path
import cairosvg,shutil
from PIL import Image
a=Path('assets');s=(a/'venus.svg').read_text()
w=s.replace('0 0 512 512','0 0 1600 512').replace('width="512"','width="1600"').replace('</svg>','<text x="565" y="331" font-family="Arial, sans-serif" font-size="247" font-weight="700" letter-spacing="18" fill="#38BDF8">VENUS</text></svg>')
(a/'wordmark.svg').write_text(w)
for n in ('wordmark','venus'):cairosvg.svg2png(url=str(a/(n+'.svg')),write_to=str(a/(n+'.png')))
im=Image.open(a/'venus.png')
im.save(a/'venus.ico',sizes=[(x,x) for x in (16,20,24,32,40,48,64,96,128,256)])
shutil.copy(a/'venus.ico',a/'installer.ico')
im.resize((48,48),Image.Resampling.LANCZOS).save(a/'compact.png')
