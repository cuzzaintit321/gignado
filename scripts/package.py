#!/usr/bin/env python3
import json, pathlib, zipfile, subprocess, struct, zlib, shutil, sys
root=pathlib.Path(__file__).resolve().parents[1]
ext=root/'extension'
subprocess.run(['node','--test',*map(str,sorted((root/'test').glob('*.test.cjs')))],check=True)
for p in ext.glob('*.js'):
    subprocess.run(['node','--check',str(p)],check=True)
manifest=json.loads((ext/'manifest.json').read_text())
def png(n):
    def chunk(t,d): return struct.pack('>I',len(d))+t+d+struct.pack('>I',zlib.crc32(t+d)&0xffffffff)
    rows=[]
    for y in range(n):
        row=bytearray([0])
        for x in range(n):
            u,v=x/n,y/n
            mark=any(abs(v-h)<.045 and abs(u-.5)<w for h,w in [( .25,.34),(.43,.25),(.61,.16),(.79,.07)])
            row.extend((34,211,238) if mark else (7,26,48))
        rows.append(row)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',n,n,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(rows)))+chunk(b'IEND',b'')
out=root/'dist';out.mkdir(exist_ok=True)
dev='--dev' in sys.argv
if dev: manifest['optional_host_permissions'].append('http://127.0.0.1/*')
target=out/('gignado-'+manifest['version']+('-dev' if dev else '')+'.zip')
with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
    for p in sorted(ext.rglob('*')):
        if not dev and p.name in ('subscription.html','subscription.js','invitations.html','invitations.js'): continue
        if not dev and p.name=='dashboard.html':
            z.writestr('dashboard.html',p.read_text().replace('<a href="invitations.html">Invitation monitor</a> · ','').replace('<a href="subscription.html">Subscription</a> · ',''))
            continue
        if p.is_file() and not p.name.startswith('.'): z.write(p,p.relative_to(ext))
    for n in (16,32,48,128): z.writestr(f'icons/icon{n}.png',png(n))
    manifest['icons']={str(n):f'icons/icon{n}.png' for n in (16,32,48,128)}
    manifest['action']['default_icon']=manifest['icons']
# Rewrite manifest without duplicate ZIP entries.
tmp=target.with_suffix('.tmp')
with zipfile.ZipFile(target) as src,zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as dst:
    for name in src.namelist():
        if name!='manifest.json': dst.writestr(name,src.read(name))
    dst.writestr('manifest.json',json.dumps(manifest,indent=2))
tmp.replace(target)
print(target)
# Extract the exact submission package for unpacked Chrome testing.
dest=out/('unpacked-dev' if dev else 'unpacked')
if dest.exists(): shutil.rmtree(dest)
with zipfile.ZipFile(target) as z: z.extractall(dest)
print(dest)
