"""Restore or verify model files against the committed per-file SHA256 manifest."""
import argparse
import hashlib
import json
from pathlib import Path
import urllib.parse
import urllib.request

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--manifest',type=Path,default=Path(__file__).resolve().parents[1]/'environment/models.lock.json')
parser.add_argument('--models-root',type=Path,default=Path('/workspace/models'))
parser.add_argument('--verify-only',action='store_true')
args=parser.parse_args()
root=args.models_root.resolve()
for model in json.loads(args.manifest.read_text()):
    for record in model['files']:
        path=(root/model['repo']/record['path']).resolve()
        if not path.is_relative_to(root):
            raise ValueError('Manifest path escapes models root')
        if not path.exists():
            if args.verify_only:
                raise FileNotFoundError(path)
            path.parent.mkdir(parents=True,exist_ok=True)
            url='https://huggingface.co/'+model['repo']+'/resolve/'+model['revision']+'/'+urllib.parse.quote(record['path'])
            partial=path.with_name(path.name+'.partial')
            digest=hashlib.sha256()
            with urllib.request.urlopen(url,timeout=120) as response, partial.open('wb') as out:
                while chunk:=response.read(8*1024*1024):
                    digest.update(chunk)
                    out.write(chunk)
            if digest.hexdigest()!=record['sha256'] or partial.stat().st_size!=record['size']:
                raise RuntimeError('Downloaded bytes mismatch: '+str(partial))
            partial.replace(path)
        else:
            with path.open('rb') as stream:
                digest=hashlib.file_digest(stream,'sha256')
            if digest.hexdigest()!=record['sha256'] or path.stat().st_size!=record['size']:
                raise RuntimeError('Existing bytes mismatch: '+str(path))
        print(json.dumps({'repo':model['repo'],'file':record['path'],'sha256':record['sha256'],'verified':True}),flush=True)
