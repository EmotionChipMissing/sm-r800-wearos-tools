#!/usr/bin/env python3
"""SM-R800 v1.0 Power Helpers. Only flash and rollback contact Download (Wireless)."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import subprocess as sp
import sys
import tarfile
import tempfile
from types import ModuleType
import uuid

ROOT = Path(__file__).resolve().parent
KIT = 'SM-R800-v1.0-Power-Helpers-v0.4.0.zip'
AP = {
    'stock': ('SM-R800-v1.0-BOOT-Rollback.tar.md5','b04d649b36134931c9ff2bfb4a7d1292818b6e9dc211c0d7fe622feaa961c4e5'),
    'aod': ('SM-R800-v1.0-AOD-Combined.tar.md5','1d6c0c12d41f254cc5d96d406a7f38a255ea80079cc6ab9d2f501dbfa6690fc8'),
    'sicd': ('SM-R800-v1.0-SICD-Control.tar.md5','5580355aced68c419d5c58cacd96d56b87a7bda3113bcf80e1bb976812910a92')
}
START='5fa7320d9ae279c2a60d37f0401a709dceb6fcdba221018f6e9bc305b650b440'
FACTORY='323690a949c2985fe0b3a715a8881c5a03a99720f83bd34ac5a3d7de33fd8c96'
DOCK='d822c295bba11ef20659240e7d0e56f2d83f48a7975fac06588996d474211413'
SICD='fbb6aed810480245d7bd815b38e324b39f4809d9165db75edb5e998d766a57ff'
V3START='251200ec1b11a17cee0fcc552d3e3ac7261603ff96a9fb158054dc8edc3b235d'
DRIVER='2a92d2275efd986c7b10daaba9ed9e3692ee1b66375095d1c814e6f0d93dddcb'
O='/oem/r800dev'
A=O+'/android/aod-clock-trial'
S=O+'/android/bt-sicd-switch'
P=O+'/android/power-helpers-v1'
PAYLOAD=('start.sh','helper.sh','dockrot.sh')
RECEIPT=ROOT/'stage-receipt.json'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition,reason):
    if not condition:
        raise ValueError(reason)


def validate(blob):
    m=re.search(rb'([0-9a-f]{32})[ \t]+[^\r\n]+\n?\Z',blob[-256:])
    require(m,'Missing AP checksum')
    data=blob[:len(blob)-256+m.start()]
    require(hashlib.md5(data).hexdigest().encode()==m[1],'Incorrect Odin checksum')
    with tarfile.open(fileobj=io.BytesIO(data),mode='r:') as t:
        items=t.getmembers()
        require(len(items)==1 and items[0].name=='dzImage' and items[0].isfile()
                and items[0].size==18874368 and t.offset+1024<=len(data)
                and not any(data[t.offset:]),'Expected one SM-R800 boot image only')


def digest(path):
    return sha(path.read_bytes())


def files():
    m = {}
    for line in (ROOT/'SHA256SUMS.txt').read_text(encoding='ascii').splitlines():
        h, name = line.split('  ',1)
        p = ROOT/name
        require(name not in m and not p.is_symlink() and p.resolve().is_relative_to(ROOT)
                and p.is_file() and digest(p)==h, 'Damaged kit file '+name)
        m[name]=h
    require(m.get('support/netodin.source')==DRIVER, 'NetOdin driver mismatch')
    for key in ('power.py','support/flash.py','support/install.py','support/inputs.json'):
        require(key in m,'Missing '+key)
    for v,(name,h) in AP.items():
        require(m.get('rollback/'+name)==h,'Rollback mismatch')
        for path in ('rollback/'+name, image(v)):
            require(path in m, 'Missing '+path)
            validate((ROOT/path).read_bytes())
        for part in PAYLOAD:
            require('payload/'+v+'/'+part in m,'Incomplete payload')
    return m, json.loads((ROOT/'support/inputs.json').read_bytes())


def image(v):
    require(v in AP,'Unknown profile')
    return 'images/SM-R800-v1.0-Power-'+v+'.tar.md5'


class Watch:
    def __init__(self,serial):
        require(bool(serial.strip()) and not serial.startswith('-'),'Specify one ADB serial')
        self.cmd=['adb','-s',serial]

    def read(self,path):
        return sp.check_output(self.cmd+['exec-out','cat',path], timeout=35)

    def sh(self,cmd):
        return sp.check_output(self.cmd+['shell',cmd],timeout=45,text=True).strip()

    def exists(self,p):
        return self.sh(f'if [ -e {p} ] || [ -L {p} ]; then echo yes; else echo no; fi')=='yes'

    def hash(self,p):
        return self.sh(f'test -f {p} && test ! -L {p} && sha256sum {p}').split()[0]

    def put(self,src,dest,h):
        if self.exists(dest):
            require(self.hash(dest)==h,'Existing file differs: '+dest)
            return
        nonce=uuid.uuid4().hex
        tmp='/data/local/tmp/r800-power-'+nonce
        part=dest+'.tmp-'+nonce
        try:
            sp.run(self.cmd+['push',str(src),tmp],check=True,timeout=60)
            self.sh(f'set -e; umask 077; set -C; test ! -L {part}; cat {tmp} > {part}; '
                    f'test "$(sha256sum {part} | cut -d " " -f1)" = {h}; '
                    f'test ! -e {dest}; test ! -L {dest}; mv {part} {dest}')
            require(self.hash(dest)==h,'Staging failed: '+dest)
        finally:
            self.sh(f'rm -f {tmp} {part}')


def identify(w, info, m):
    for prop, want in [('ro.hardware','r800'), ('ro.product.device','r11btwifi'),
                       ('ro.build.id','RWDC.230905.003'), ('ro.build.version.sdk','30'),
                       ('sys.boot_completed','1')]:
        require(w.sh('getprop '+prop)==want,'Unsupported device or boot incomplete: '+prop)
    require(w.read('/proc/device-tree/model').rstrip(b'\0')==b'GALILEO-LARGE-BT','Board mismatch')
    require(w.sh('am get-current-user')=='0','Only the primary watch user is supported')
    note=struct.pack('<III',4,20,3)+b'GNU\0'
    notes=w.read('/sys/kernel/notes')
    require(note in notes,'Kernel ID unavailable')
    kernel=notes.split(note,1)[1][:20].hex()
    require(w.hash(O+'/start.sh')==START,'Unexpected original start script')
    for path in [O,O+'/android',A,S,P]:
        w.sh('test ! -L '+path)
    for path in [O+'/android/DEV',O+'/android/SLEEP',A+'/pending',S+'/bypassed']:
        require(not w.exists(path),'Unsupported maintenance, test or bypass state: '+path)
    require(w.exists(O+'/android/BOOT_ANDROID'),'Wear OS startup is not selected')
    clock=w.exists(A+'/enabled')
    switch=w.exists(S+'/enabled')
    for file, enabled in ((A+'/enabled',clock),(S+'/enabled',switch)):
        if enabled:
            w.sh(f'test -f {file} && test ! -L {file}')
    jar=w.hash('/system/framework/services.jar')
    if clock:
        require(kernel in info['boot_variants']['combined']['kernel_build_ids'],'Unexpected AOD kernel')
        require(jar==info['framework']['output_sha256']==w.hash(A+'/services.jar')
                and w.hash(A+'/start.sh')==info['startup']['output_sha256'],'Unknown AOD startup')
        if switch:
            require(w.hash(S+'/start.sh')==V3START and w.hash(S+'/helper.sh')==SICD,'Unknown SICD helper')
        variant='sicd' if switch else 'aod'
    else:
        require(not switch and kernel in info['upstream_kernel_build_ids']
                and jar==info['stock_services_sha256'],'Use stock v1.0 or a kept Combined AOD/SICD release')
        variant='stock'
    pair=(w.hash(O+'/android-helper.sh'),w.hash(O+'/dockrot.sh'))
    new=tuple(m[f'payload/{variant}/{part}'] for part in PAYLOAD[1:])
    base=(SICD if switch else FACTORY,DOCK)
    state='active' if pair==new else 'inactive' if pair==base else 'unknown'
    print('SM-R800 /',variant,'/ power helpers:',state)
    return variant,state


def flags(w):
    result=set()
    for flag in ('once','used','keep'):
        path=P+'/'+flag
        if w.exists(path):
            w.sh(f'test -f {path} && test ! -L {path} && test ! -s {path}')
            result.add(flag)
    return result


def payload(w,v,m,needed):
    for part in PAYLOAD:
        p=P+'/'+part
        if needed or w.exists(p):
            require(w.hash(p)==m['payload/'+v+'/'+part], 'Missing or modified '+part)


def ready(w,info,m):
    v,state=identify(w,info,m)
    require(state=='inactive','Unknown or already active helper. Use status.')
    require(not flags(w),'Previous trial found. Use status or disable.')
    require(w.sh('cat /sys/class/power_supply/ac/online')=='1','Place watch on original charger')
    require(50<=int(w.sh('cat /sys/class/power_supply/battery/capacity'))<=100,'Charge to at least 50%')
    require(50<=int(w.sh('cat /sys/class/power_supply/battery/temp'))<380,'Check battery temperature')
    w.sh('test -w '+O+'/android')
    payload(w,v,m,False)
    return v


def stage(w,info,m,expected):
    require(not RECEIPT.exists(),'A stage receipt already exists. Use the same watch or start from a fresh extraction.')
    v=ready(w,info,m)
    require(v==expected,'Profile differs from selection')
    w.sh(f'umask 077; mkdir -p {P} && test ! -L {P} && test -w {P}')
    for part in PAYLOAD:
        name='payload/'+v+'/'+part
        w.put(ROOT/name,P+'/'+part,m[name])
    require(ready(w,info,m)==v,'Preflight changed')
    payload(w,v,m,True)
    w.sh(f'set -e; cd {P}; umask 077; set -C; : > once; sync')
    require(flags(w)=={'once'},'Trial marker missing')
    with RECEIPT.open('x',encoding='ascii') as f:
        json.dump({'profile':v,'sha256':m[image(v)]},f)
    print('Trial staged. Keep this folder. Original rollback profile:',v)


def action(w,info,m,cmd,profile=None):
    if cmd=='stage':
        stage(w,info,m,profile)
        return
    if cmd=='preflight':
        print('Preflight passed. No changes. Profile:',ready(w,info,m))
        return
    v,state=identify(w,info,m)
    marks=flags(w)
    print('Markers:',', '.join(sorted(marks)) or 'none')
    if cmd=='status':
        if state=='unknown':
            raise ValueError('Unrecognized helper combination. Do not keep it.')
        return
    require(cmd in ('keep','disable','clean'),'Unknown operation')
    if cmd=='keep':
        require(state=='active' and marks=={'used'},'Only a successful one-boot trial can be kept')
        payload(w,v,m,True)
        w.sh(f'set -e; cd {P}; test -f used; test ! -e keep; mv used keep; sync')
        require(flags(w)=={'keep'},'Could not confirm persistence')
        print('Both helpers requested for future normal starts.')
    elif cmd=='disable':
        require(marks,'No power helper flags present')
        w.sh('set -e; cd '+P+'; rm -f '+' '.join(sorted(marks))+'; sync')
        require(not flags(w),'Disable failed')
        if RECEIPT.exists(): RECEIPT.unlink()
        print('Trial disabled. Restart normally. Boot image unchanged.')
    else:
        require(state=='inactive' and not marks,'Disable and restart first')
        payload(w,v,m,False)
        if w.exists(P):
            w.sh('set -e; cd '+P+'; rm -f start.sh helper.sh dockrot.sh; cd /; rmdir '+P+'; sync')
        if RECEIPT.exists(): RECEIPT.unlink()
        print('Staged files removed. Boot image unchanged.')


def driver():
    sys.path.insert(0,str(ROOT/'support'))
    import flash
    mod=ModuleType('netodin')
    src=(ROOT/'support/netodin.source').read_bytes()
    require(sha(src)==DRIVER==flash.NETODIN_SHA256,'NetOdin driver mismatch')
    exec(compile(src,'netodin.source','exec'),mod.__dict__)
    flash.guard_flasher(mod)
    # Replace the upstream example model in prompts only. No fallback partition map.
    def message(*args, **kwargs):
        if args and isinstance(args[0], str):
            require('Device did not supply PIT' not in args[0], 'No live partition table. Stopping.')
            line=args[0].replace('SM-R810-xxxx','SM-R800').replace('SM-R810','SM-R800')
            args=(line.replace('Mac/Linux Wi-Fi','computer Wi-Fi'), *args[1:])
        print(*args, **kwargs)
    mod.print=message
    return mod


def transfer(v,restore,m):
    require(v in AP,'Choose the original profile')
    if restore:
        name='rollback/'+AP[v][0]
    else:
        name=image(v)
        require(RECEIPT.is_file() and json.loads(RECEIPT.read_bytes())==
                {'profile':v,'sha256':m[name]},'Stage this profile on this watch first')
    data=(ROOT/name).read_bytes()
    require(sha(data)==m[name],'AP digest changed')
    validate(data)
    print('SM-R800 BOOT ONLY:',name)
    print('A failed transfer can break wireless recovery. Verify model, stable dock, charge and AP.')
    answer=input('Type SM-R800 '+v+' to '+('restore boot' if restore else 'install the trial')+': ')
    require(answer.strip()=='SM-R800 '+v,'Cancelled before transfer')
    mod=driver()
    with tempfile.TemporaryDirectory(prefix='r800-power-') as td:
        path=Path(td)/Path(name).name
        path.write_bytes(data)
        require(digest(path)==m[name],'Temporary file mismatch')
        print('Use only the SM-R800 wireless download AP. Keep the watch docked.',flush=True)
        mod.flash_ap_package(str(path))
    RECEIPT.unlink(missing_ok=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    cmds=parser.add_subparsers(dest='cmd',required=True)
    cmds.add_parser('check',help='Verify extracted files on this PC')
    for cmd in ('preflight','status','stage','keep','disable','clean','flash','rollback'):
        p=cmds.add_parser(cmd)
        if cmd not in ('flash','rollback'):
            p.add_argument('--serial',required=True,help='Exact serial from adb devices')
        if cmd in ('stage','flash','rollback'):
            p.add_argument('--profile',required=True,choices=sorted(AP))
    args=parser.parse_args()
    try:
        m,info=files()
        if args.cmd=='check':
            driver()
            print('Checks passed for 3 trial images, 3 rollback images, payloads and transfer driver.')
        elif args.cmd in ('flash','rollback'):
            transfer(args.profile,args.cmd=='rollback',m)
        else:
            action(Watch(args.serial),info,m,args.cmd,getattr(args,'profile',None))
    except (OSError,ValueError,sp.SubprocessError,KeyError,EOFError,IndexError) as e:
        parser.exit(1,'Stopped: '+str(e)+'\n')


if __name__=='__main__':
    main()
