"""Build v0.4.0 from pinned public inputs. Does not connect to a device."""
from pathlib import Path
import gzip
import hashlib
import io
import json
import lzma
import re
import subprocess as sp
import sys
import tarfile
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import check as patches
from power import AP, KIT, require, sha, validate, START, FACTORY, DOCK, SICD, V3START

INPUT = '2b24e0daac809080635c58b713b93c335da0e51efc0afc05b12dd179276cc84d'
OFFSET = 0xf88b9c
STOCK_PATH = b'/data/r800dev/start.sh'
WRAPPER = b'/r800-aod-start.sh'


def replace(body, needle, value):
    require(body.count(needle) == 1, 'Expected one insertion point')
    return body.replace(needle, value)


def lf(p):
    return p.read_bytes().replace(b'\r\n', b'\n')


def xz(cpio):
    return lzma.compress(cpio, check=lzma.CHECK_CRC32,
                         filters=[dict(id=lzma.FILTER_LZMA2, preset=9, dict_size=65536)])


def unpack(blob):
    validate(blob)
    with tarfile.open(fileobj=io.BytesIO(blob), mode='r:') as t:
        entry, = t.getmembers()
        return entry, t.extractfile(entry).read()


def image(original, template, variant, script):
    entry, raw = unpack(original)
    # The stock image has four alignment bytes before the little-endian size.
    size = 3976 if variant=='stock' else 4388
    tail = OFFSET + (3980 if variant=='stock' else size)
    count = int.from_bytes(raw[tail:tail+4], 'little')
    require(0 < count <= size, 'Wrong initramfs length')
    import zlib
    pos = raw.index(b'IKCFG_ST') + 8
    require(b'CONFIG_RD_XZ=y\n' in zlib.decompress(raw[pos:],31), 'No XZ support')
    packed = raw[OFFSET:OFFSET+count]
    cpio = lzma.decompress(packed) if variant=='sicd' else gzip.decompress(packed)
    require(cpio[1708:1712]==b'\x7fELF' and cpio[8788:8794]==b'070701', 'Init layout')
    prefix = cpio[:8788]
    if variant=='stock':
        require(cpio[8898:8909]==b'TRAILER!!!\0', 'Stock trailer')
        prefix = replace(prefix, STOCK_PATH, WRAPPER.ljust(len(STOCK_PATH),b'\0'))
    else:
        require(cpio[8898:8916]==WRAPPER[1:]+b'\0','Wrapper location')
    require(prefix[1708:]==template[1708:8788], 'Existing init differs beyond script name')
    require(template[8788:8794]==b'070701' and template[8898:8916]==WRAPPER[1:]+b'\0','Template')
    trailer = 8916 + ((int(template[8842:8850],16)+3)&~3)
    require(template[trailer+110:trailer+121]==b'TRAILER!!!\0','Newc trailer')
    archive = (prefix + template[8788:8842] + f'{len(script):08x}'.encode()
               + template[8850:8916] + script + b'\0'*(-len(script)%4) + template[trailer:trailer+124])
    archive += b'\0' * (-len(archive)%512)
    data = xz(archive)
    print(variant, 'XZ bytes', len(data), 'of',size)
    require(len(data)<=size and lzma.decompress(data)==archive,'Packing failed')
    result = raw[:OFFSET]+data.ljust(tail-OFFSET,b'\0')+len(data).to_bytes(4,'little')+raw[tail+4:]
    require(len(result)==len(raw) and result[:OFFSET]==raw[:OFFSET] and
            result[tail+4:]==raw[tail+4:], 'Change outside initramfs')
    buf=io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w', format=tarfile.USTAR_FORMAT) as t:
        t.addfile(entry,io.BytesIO(result))
    tar=buf.getvalue()
    name='SM-R800-v1.0-Power-'+variant+'.tar'
    out=tar+f'{hashlib.md5(tar).hexdigest()}  {name}\n'.encode()
    validate(out)
    return name+'.md5',out


def patched(root):
    with tempfile.TemporaryDirectory() as td:
        folder=Path(td)/'payload'
        folder.mkdir()
        for name,expected in patches.BASE.items():
            body=sp.check_output(['git','-C',root,'show',patches.REV+':payload/'+name])
            patches.verify(body,expected)
            (folder/name).write_bytes(body)
        for patch,name,expected in patches.PATCHES[:2]:
            sp.run(['git','-c','core.autocrlf=false','apply',HERE.parent/patch],cwd=td,check=True)
            patches.verify((folder/name).read_bytes(),expected)
        return (folder/'android-helper.sh').read_bytes(), (folder/'dockrot.sh').read_bytes()


def assemble(base, upstream):
    blob=base.read_bytes()
    require(sha(blob)==INPUT,'Expected the original v0.3.0 complete kit')
    z=zipfile.ZipFile(io.BytesIO(blob))
    files={n:z.read(n) for n in z.namelist()
           if n.startswith('kernel-source/') or n in ('LICENSE','UPSTREAM-LICENSE','support/netodin.source',
                                                       'support/flash.py','support/install.py','support/inputs.json')}
    info=json.loads(files['support/inputs.json'])
    helper,rotation=patched(upstream)
    def original(name):
        return sp.check_output(['git','-C',upstream,'show',patches.REV+':payload/'+name])
    stock=original('start.sh')
    require(sha(stock)==START and sha(original('android-helper.sh'))==FACTORY,'Upstream mismatch')
    require(sha(original('dockrot.sh'))==DOCK,'Rotation mismatch')
    s3=z.read('support/start.sh')
    h3=z.read('support/helper.sh')
    require(sha(s3)==V3START and sha(h3)==SICD,'Unexpected v3 scripts')
    # Recover the public AOD startup by removing only the pinned SICD bind hook.
    s2=s3[:s3.index(b'    # A verified in-memory bind')] + s3[s3.index(b'\t# Our composer (zero-copy DECON present)'):]
    require(sha(s2)==info['startup']['output_sha256'],'AOD mismatch')
    old=original('android-helper.sh')
    a=b'      d0=$(irq); tframe=$($B date +%s); last=0'
    b=b'        # grace: a freshly'
    quiet=replace(h3,old[old.index(a):old.index(b)],helper[helper.index(a):helper.index(b)])
    require(quiet.replace(helper[helper.index(a):helper.index(b)],old[old.index(a):old.index(b)])==h3,'SICD edit')
    _,raw=unpack(z.read('images/'+AP['aod'][0]))
    template=gzip.decompress(raw[OFFSET:OFFSET+4388])
    require(sha(template)=='2b34c6e1fccb21c36821db8c1cedef9b366135f1c4ef40dc8a48ad5d44b8295a','Template')
    for variant, (name,digest) in AP.items():
        rollback=z.read('images/'+name)
        require(sha(rollback)==digest, 'Rollback mismatch')
        files['rollback/'+name]=rollback
        active=quiet if variant=='sicd' else helper
        overlay=lf(HERE/'overlay.sh')
        for tag,h in [('BASE', SICD if variant=='sicd' else FACTORY),('HELPER',sha(active)),
                      ('DOCKBASE',DOCK),('DOCK',sha(rotation))]:
            overlay=replace(overlay,('@'+tag+'@').encode(),h.encode())
        needle=b'\t# Our composer (zero-copy DECON present)'
        start=replace({'stock':stock,'aod':s2,'sicd':s3}[variant],needle,overlay+b'\n'+needle)
        hook=replace(lf(HERE/'select.sh'),b'@START@',sha(start).encode())
        if variant=='stock':
            wrapper=b'#!/bin/sh\nB=/data/r800dev/bin/busybox\n'+hook+b'exec "$B" sh /data/r800dev/start.sh\n'
        else:
            prev='sicd-wrapper.sh' if variant=='sicd' else 'boot-wrapper.sh'
            target=b'exec "$B" sh "$runtime/'+(b'power-start.sh' if variant=='sicd' else b'start.sh')+b'"'
            prior=files['kernel-source/'+prev]
            old_cpio=lzma.decompress(unpack(rollback)[1][OFFSET:][:4092]) if variant=='sicd' else template
            require(old_cpio[8916:8916+int(old_cpio[8842:8850],16)]==prior,'Previous wrapper differs')
            wrapper=replace(prior,target,hook+target)
        files['kernel-source/power-'+variant+'.sh']=wrapper
        for key,body in [('helper.sh',active),('start.sh',start),('dockrot.sh',rotation)]:
            files['payload/'+variant+'/'+key]=body
        result,ap=image(rollback,template,variant,wrapper)
        files['images/'+result]=ap
    return files


def package(base, upstream, out):
    files=assemble(base,upstream)
    for name in ('power.py','README.md','test_power.py'):
        files[name]=lf(HERE/name)
    for name in ('check.py','dock-rotation.patch','quiet-watchdog.patch'):
        files['src/power-helpers/'+name]=lf(HERE.parent/name)
    for name in ('build.py','select.sh','overlay.sh','power.py','README.md','test_power.py'):
        files['src/power-helpers/kit/'+name]=lf(HERE/name)
    for name in ('r800.config','r800-wearos.patch'):
        files['kernel-source/stock/'+name]=sp.check_output(
            ['git','-C',upstream,'show',patches.REV+':src/kernel/'+name])
    files['kernel-source/README.md']=(
        b'# Power Helpers v0.4.0\n\n'
        b'The three power-*.sh files are the exact trial wrappers. See ../README.md '
        b'and ../src/power-helpers/kit/build.py for this release. The stock/ folder '
        b'contains the Depth118 kernel inputs for the stock profile only. The other '
        b'two profiles use the AOD kernel. All three profiles retain their base kernel '
        b'outside the initramfs slot. The notes below are from v0.3.0. References '
        b'to its old builder are relative to the [v0.3.0 kit]'
        b'(https://github.com/EmotionChipMissing/sm-r800-wearos-tools/releases/tag/v0.3.0).\n\n'
        +files['kernel-source/README.md'])
    files['SHA256SUMS.txt']=''.join(f'{sha(data)}  {name}\n' for name,data in sorted(files.items())).encode('ascii')
    out.mkdir(parents=True,exist_ok=True)
    kit=out/KIT
    with zipfile.ZipFile(kit,'w') as z:
        for name,data in sorted(files.items()):
            item=zipfile.ZipInfo(name,(2026,12,17,0,0,0))
            item.create_system=3
            item.external_attr=0o100644<<16
            z.writestr(item,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    with zipfile.ZipFile(kit) as z:
        require(sorted(z.namelist())==sorted(files) and all(z.read(n)==d for n,d in files.items()),
                'ZIP readback failed')
    line=f'{sha(kit.read_bytes())}  {KIT}\n'
    (out/'SHA256SUMS.txt').write_bytes(line.encode('ascii'))
    print(line,end='')


if __name__=='__main__':
    if len(sys.argv)!=4:
        sys.exit('Usage: python build.py ORIGINAL_V0.3.0_KIT.zip DEPTH118_CHECKOUT OUTPUT_DIRECTORY')
    package(*[Path(name).resolve() for name in sys.argv[1:]])
