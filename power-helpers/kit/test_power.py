"""Offline release tests. Run in an extracted kit. No watch, ADB, listener or mounts."""
import contextlib
import gzip
import io
import json
import lzma
import shutil
import subprocess as sp
from pathlib import Path
import struct
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import power as p


class Device:
    def __init__(self, variant, info):
        self.variant=variant
        self.props={'ro.hardware':'r800', 'ro.product.device':'r11btwifi','ro.build.id':'RWDC.230905.003',
                    'ro.build.version.sdk':'30','sys.boot_completed':'1'}
        self.power={'online':'1','capacity':'50','temp':'250'}
        self.board=b'GALILEO-LARGE-BT\0'
        self.paths={p.O+'/android/BOOT_ANDROID':''}
        self.h={p.O+'/start.sh':p.START,p.O+'/android-helper.sh':p.FACTORY,p.O+'/dockrot.sh':p.DOCK,
                '/system/framework/services.jar':info['stock_services_sha256']}
        self.kernel=info['upstream_kernel_build_ids'][0]
        if variant!='stock':
            self.kernel=info['boot_variants']['combined']['kernel_build_ids'][0]
            self.paths[p.A+'/enabled']=''
            self.h[p.A+'/start.sh']=info['startup']['output_sha256']
            self.h['/system/framework/services.jar']=self.h[p.A+'/services.jar']=info['framework']['output_sha256']
        if variant=='sicd':
            self.paths[p.S+'/enabled']=''
            self.h[p.S+'/start.sh']=p.V3START
            self.h[p.S+'/helper.sh']=self.h[p.O+'/android-helper.sh']=p.SICD

    def read(self,name):
        if name=='/proc/device-tree/model':
            return self.board
        assert name=='/sys/kernel/notes'
        return struct.pack('<III',4,20,3)+b'GNU\0'+bytes.fromhex(self.kernel)

    def exists(self,name):
        return name in self.paths or name in self.h

    def hash(self,name):
        return self.h[name]

    def put(self,src,dest,digest):
        assert p.digest(src)==digest and dest.startswith(p.P+'/')
        self.h[dest]=digest

    def sh(self,cmd):
        if cmd.startswith('getprop '): return self.props[cmd.split()[1]]
        if cmd=='am get-current-user': return '0'
        if cmd.startswith('cat /sys/class/power_supply/'): return self.power[cmd.split('/')[-1]]
        if cmd.startswith('test '): return ''
        if cmd.startswith('umask 077; mkdir'):
            self.paths[p.P]=''
        elif ': > once' in cmd:
            self.paths[p.P+'/once']=''
        elif 'mv used keep' in cmd:
            self.paths[p.P+'/keep']=self.paths.pop(p.P+'/used')
        elif 'rmdir ' in cmd:
            for name in p.PAYLOAD: del self.h[p.P+'/'+name]
            del self.paths[p.P]
        elif 'rm -f keep;' in cmd:
            del self.paths[p.P+'/keep']
        else:
            raise AssertionError(cmd)
        return ''


def boot(path):
    with tarfile.open(p.ROOT/path,mode='r:') as t:
        return t.extractfile('dzImage').read()


class Release(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m,cls.info=p.files()

    def setUp(self):
        td=tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        for ctx in (patch.object(p,'RECEIPT',Path(td.name)/'test.json'),
                    contextlib.redirect_stdout(io.StringIO())):
            ctx.__enter__()
            self.addCleanup(ctx.__exit__,None,None,None)

    def test_trial_and_removal(self):
        for v in p.AP:
            with self.subTest(v=v):
                w=Device(v,self.info)
                base=w.h.copy()
                def run(cmd):
                    p.action(w,self.info,self.m,cmd,v)
                run('preflight')
                run('stage')
                self.assertEqual(p.flags(w),{'once'})
                self.assertEqual(json.loads(p.RECEIPT.read_bytes())['profile'],v)
                self.assertRaises(ValueError,run,'keep')
                w.paths[p.P+'/used']=w.paths.pop(p.P+'/once')
                w.h[p.O+'/android-helper.sh']=w.h[p.P+'/helper.sh']
                self.assertRaises(ValueError,run,'keep')
                w.h[p.O+'/dockrot.sh']=w.h[p.P+'/dockrot.sh']
                run('status')
                run('keep')
                self.assertEqual(p.flags(w),{'keep'})
                self.assertRaises(ValueError,run,'clean')
                run('disable')
                w.h.update(base)
                run('clean')
                self.assertEqual(w.h,base)
                self.assertFalse(p.RECEIPT.exists())

    def test_preflight_refusals(self):
        for attr,key,val in [('props','ro.hardware','r810'),('power','online','0'),
                             ('power','capacity','49'),('power','temp','380'),
                             ('paths',p.O+'/android/DEV',''),('paths',p.O+'/android/SLEEP',''),
                             ('paths',p.A+'/pending',''),('paths',p.S+'/bypassed',''),
                             ('h',p.O+'/start.sh','custom'),('h',p.O+'/android-helper.sh','custom'),
                             ('h',p.S+'/start.sh','other'),('h',p.A+'/services.jar','other'),
                             ('h',p.O+'/dockrot.sh','other'),('paths',p.P+'/used','')]:
            w=Device('sicd',self.info)
            getattr(w,attr)[key]=val
            with self.subTest(key=key):
                self.assertRaises(ValueError,p.ready,w,self.info,self.m)
        for key,val in [('board',b'OTHER'),('kernel','ff'*20)]:
            w=Device('stock',self.info)
            setattr(w,key,val)
            self.assertRaises(ValueError,p.ready,w,self.info,self.m)

    def test_transfer_selection(self):
        with patch.object(p,'driver') as driver, patch('builtins.input') as prompt:
            driver.return_value.flash_ap_package.side_effect=lambda path: sent.append(p.digest(Path(path)))
            for v,(name,digest) in p.AP.items():
                sent=[]
                prompt.return_value='SM-R800 '+v
                self.assertRaises(ValueError,p.transfer,v,False,self.m)
                p.stage(Device(v,self.info),self.info,self.m,v)
                other=next(a for a in p.AP if a!=v)
                with self.assertRaisesRegex(ValueError,'Stage this profile'):
                    p.transfer(other,False,self.m)
                prompt.return_value='no'
                self.assertRaises(ValueError,p.transfer,v,False,self.m)
                prompt.return_value='SM-R800 '+v
                p.transfer(v,False,self.m)
                self.assertFalse(p.RECEIPT.exists())
                p.transfer(v,True,self.m)
                self.assertEqual(sent,[self.m[p.image(v)],digest])

    def test_guard(self):
        d=p.driver()
        self.assertRaises(ValueError,d.parse_pit,b'not a watch partition table')
        self.assertRaises(ValueError,d.send_control_packet,None,d.CMD_FILE_TRANSFER,0)
        self.assertRaises(ValueError,d.print,'Device did not supply PIT')
        for v,(name,digest) in p.AP.items():
            for path in [p.image(v), 'rollback/'+name]:
                self.assertTrue(d.verify_md5(str(p.ROOT/path)))
        bad=bytearray((p.ROOT/p.image('stock')).read_bytes())
        bad[800]^=1
        self.assertRaises(ValueError,p.validate,bytes(bad))

    def test_startup_simulation(self):
        shell=shutil.which('sh')
        if not shell and Path('C:/Program Files/Git/usr/bin/sh.exe').is_file():
            shell='C:/Program Files/Git/usr/bin/sh.exe'
        if not shell:
            self.skipTest('Optional POSIX sh unavailable')
        # Run only the two inserted blocks against relative test paths.
        # Startup dispatch and all mount operations are replaced with trace outputs.
        for v in p.AP:
            with self.subTest(v=v), tempfile.TemporaryDirectory() as td:
                folder=Path(td)
                payload=p.ROOT/'payload'/v
                header='''PATH=/usr/bin:/bin:$PATH
B=bb
bb() {
    case "$1" in
      sha256sum) shift; if command -v sha256sum >/dev/null; then sha256sum "$@"; else shasum -a 256 "$@"; fi ;;
      cut|cp|mv|chmod|grep) command "$@" ;;
      umount) echo undone ;;
      *) exit 99 ;;
    esac
}
mount() { echo bind; [ "$2" != "ram/r800-quiet" ] || [ -z "$FAIL" ]; }
log() { echo active; }
'''
                def run(s,env=''):
                    mapped=s.replace('/data/r800dev/android','state').replace('/proc/cmdline','cmdline')
                    mapped=mapped.replace('/newroot/oem/r800dev','originals').replace('/tmp/r800-','ram/r800-')
                    result=sp.run([shell,'-s'],cwd=td,input=(header+env+'\n'+mapped).encode(),
                                  capture_output=True,timeout=12,check=True)
                    return result.stdout.decode().split()
                for sub in ('originals','ram','state/power-helpers-v1'):
                    (folder/sub).mkdir(parents=True)
                stage=folder/'state/power-helpers-v1'
                for part in p.PAYLOAD: shutil.copyfile(payload/part,stage/part)
                script=(p.ROOT/'kernel-source'/('power-'+v+'.sh')).read_text(encoding='utf-8')
                sel=script[script.index('P=/data/r800dev/android/power-helpers-v1'):].split('exec "$B" sh "$Q"')[0]
                sel+='echo trial\nelse\n    echo fallback\nfi\n'
                cmdline=folder/'cmdline'
                cmdline.write_text('normal')
                self.assertEqual(run(sel),['fallback'])
                (stage/'once').touch()
                for mode in ('bootmode=wireless-download','systemd.unit=charging-mode.target'):
                    cmdline.write_text(mode)
                    self.assertEqual(run(sel),['fallback'])
                    self.assertTrue((stage/'once').exists())
                cmdline.write_text('normal')
                (folder/'state/DEV').touch()
                self.assertEqual(run(sel),['fallback'])
                (folder/'state/DEV').unlink()
                self.assertEqual(run(sel),['trial'])
                self.assertTrue((stage/'used').exists())
                self.assertEqual(run(sel),['fallback'])
                (stage/'used').rename(stage/'keep')
                self.assertEqual(run(sel),['trial'])
                (stage/'start.sh').write_bytes(b'changed')
                self.assertEqual(run(sel),['fallback'])
                src=(payload/'start.sh').read_text(encoding='utf-8')
                block=src[src.index('# Both original paths remain'):src.index('\t# Our composer (zero-copy DECON present)')]
                for part,h in [('android-helper.sh',p.SICD if v=='sicd' else p.FACTORY),('dockrot.sh',p.DOCK)]:
                    item=folder/'originals'/part
                    item.write_bytes(b'base '+part.encode())
                    block=block.replace(h,p.digest(item))
                self.assertEqual(run(block,'WDM=wireless-download'),[])
                self.assertEqual(run(block,'WDM= FAIL='),['bind','bind','active'])
                self.assertEqual(run(block,'WDM= FAIL=yes'),['bind','bind','undone'])
                (stage/'helper.sh').write_bytes(b'changed')
                self.assertEqual(run(block,'WDM='),[])

    def test_boot_boundaries_and_pins(self):
        start=0xf88b9c
        for v,(name,digest) in p.AP.items():
            raw=boot(p.image(v))
            old=boot('rollback/'+name)
            end=start+(3980 if v=='stock' else 4388)
            self.assertEqual(raw[:start],old[:start])
            self.assertEqual(raw[end+4:],old[end+4:])
            def archive(b):
                n=int.from_bytes(b[end:end+4],'little')
                body=b[start:start+n]
                return gzip.decompress(body) if body.startswith(b'\x1f\x8b') else lzma.decompress(body)
            new=archive(raw)
            prefix=archive(old)[:8788]
            if v=='stock':
                prefix=prefix.replace(b'/data/r800dev/start.sh',b'/r800-aod-start.sh'+b'\0'*4)
            self.assertEqual(prefix,new[:8788])
            wrapper=(p.ROOT/'kernel-source'/('power-'+v+'.sh')).read_bytes()
            self.assertEqual(new[8916:8916+int(new[8842:8850],16)],wrapper)
            self.assertIn(self.m['payload/'+v+'/start.sh'].encode(),wrapper)
            s=(p.ROOT/'payload'/v/'start.sh').read_bytes()
            for part in p.PAYLOAD[1:]:
                self.assertIn(self.m['payload/'+v+'/'+part].encode(),s)
            self.assertIn(p.DOCK.encode(),s)
            self.assertIn((p.SICD if v=='sicd' else p.FACTORY).encode(),s)
            self.assertNotIn(b'@START@',wrapper)


if __name__=='__main__':
    unittest.main(verbosity=2)
