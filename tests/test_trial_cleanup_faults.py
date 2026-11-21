"""Exercise production evidence shell block with fake encryption and no private data."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
class CleanupFaultTest(unittest.TestCase):
    def test_exit_trap_cleans_on_tar_encrypt_and_size_check_failures(self):
        workflow=(ROOT/'.github/workflows/supervised-api-trial.yml').read_text()
        block=workflow.split("          trap 'shred -u /tmp/supervised-api-trial-evidence.tgz",1)[1]
        block="trap 'shred -u /tmp/supervised-api-trial-evidence.tgz"+block.split('      - name:',1)[0]
        # Last run block ends before the upload uses step as well.
        block=block.split('      - uses:',1)[0]
        block='\n'.join(line[10:] if line.startswith('          ') else line for line in block.splitlines())
        for mode in ('tar-fails','encrypt-fails','empty-ciphertext','success'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as temp:
                root=Path(temp);stage=root/'stage';stage.mkdir();(stage/'synthetic').write_text('synthetic-only')
                plain=root/'evidence.tgz';encrypted=root/'evidence.tgz.enc';bindir=root/'bin';bindir.mkdir()
                helpers={'tar': '#!/bin/sh\ntouch "$2"\n'+('exit 1\n' if mode=='tar-fails' else 'exit 0\n'),
                    'openssl': '#!/bin/sh\nwhile [ "$1" != "-out" ]; do shift; done\nshift\n'+('exit 1\n' if mode=='encrypt-fails' else 'touch "$1"\n' if mode=='empty-ciphertext' else 'printf encrypted > "$1"\n'),
                    'shred': '#!/bin/sh\nrm -f "$2"\n'}
                for name,text in helpers.items():
                    p=bindir/name;p.write_text(text);p.chmod(0o700)
                script=block.replace('/tmp/supervised-api-trial-evidence.tgz.enc',str(encrypted)).replace('/tmp/supervised-api-trial-evidence.tgz',str(plain)).replace('/tmp/supervised-api-trial',str(stage))
                result=subprocess.run(['bash','-euc',script],env=dict(os.environ,PATH=str(bindir)+':'+os.defpath),capture_output=True)
                self.assertFalse(plain.exists(), result.stderr)
                self.assertEqual(mode=='success',result.returncode==0)
                if mode=='success':self.assertEqual(b'encrypted',encrypted.read_bytes())
