"""Hash pinned downloaded model files without loading model code or weights."""
import hashlib
import json
from pathlib import Path
import urllib.request

jobs = [
 ('RedHatAI/Ripple-65B-Preview-NVFP4','b23d6f294102d2266a77f166bd0a35574579810b'),
 ('ricursiveAI/Ripple-65B-Preview-DFlash2','35609b3be3dd08a822b3ba1257c1ea5dd6f87632'),
]
root=Path('/workspace/ripple-opt')
root.mkdir(exist_ok=True)
records=[]
for repo,rev in jobs:
    with urllib.request.urlopen(f'https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true',timeout=60) as response:
        info=json.load(response)
    files=[]
    for item in info['siblings']:
        path=Path('/workspace/models')/repo/item['rfilename']
        with path.open('rb') as stream:
            digest=hashlib.file_digest(stream,'sha256').hexdigest()
        expected=(item.get('lfs') or {}).get('sha256')
        if expected and expected != digest:
            raise RuntimeError(f'Hash mismatch: {path}')
        if item.get('size') is not None and path.stat().st_size != item['size']:
            raise RuntimeError(f'Size mismatch: {path}')
        files.append({'path':item['rfilename'],'size':path.stat().st_size,'sha256':digest,'expected_lfs_sha256':expected})
        print(json.dumps({'repo':repo,'path':item['rfilename'],'verified':True}),flush=True)
    records.append({'repo':repo,'revision':rev,'files':files})
    (root/'models.lock.json').write_text(json.dumps(records,indent=2))
print('All model files hashed and LFS hashes matched.',flush=True)
