from pathlib import Path
import zipfile
with zipfile.ZipFile('Venus-Portable.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
    for f in Path('portable').rglob('*'):
        if f.is_file() and '__pycache__' not in f.parts:z.write(f,Path('Venus')/f.relative_to('portable'))
