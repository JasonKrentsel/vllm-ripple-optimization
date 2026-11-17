"""Pinned wheel archive helper. inventory/verify are offline; select fetches metadata;
fetch explicitly downloads original wheel bytes. Never installs or resolves dependencies.
"""
import argparse
import concurrent.futures
import hashlib
import html.parser
import io
import itertools
import json
from pathlib import Path
import re
import shutil
import urllib.parse
import urllib.request
import zipfile

VERIFIER_VERSION = 3
METADATA_MATCH_MODE = 'utf8_universal_newlines_text_sha256'


def canon(name): return re.sub(r'[-_.]+', '-', name).lower()
def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(8*1024*1024),b''):h.update(chunk)
    return h.hexdigest()
def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')
def metadata_get(url):
    if not url.startswith('https://'):raise ValueError('HTTPS required')
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Ripple-pinned-artifact-audit/1'}),timeout=30) as response:
        data=response.read(16*1024*1024+1)
    if len(data)>16*1024*1024:raise ValueError('Metadata size limit')
    return data


def inventory(lock,provenance):
    text=lock.read_text(encoding='utf-8-sig').replace('\\\n',' ')
    pins={}
    for line in text.splitlines():
        line=line.strip()
        if not line or line.startswith('#'):continue
        m=re.match(r'([\w.-]+)(?:==([^\s;]+)|\s+@\s+(\S+))',line)
        if not m:raise ValueError('Unsupported lock line: '+line[:80])
        name,version,url=m.groups();hashes=re.findall(r'(?:--hash=sha256:|#sha256=)([0-9a-f]{64})',line)
        if not hashes:raise ValueError('No archive hashes for '+name)
        pins[canon(name)]={'name':canon(name),'version':version,'original_direct_url':url,'allowed_archive_sha256':sorted(set(hashes))}
    distributions=json.loads(provenance.read_text())['distributions']
    if set(pins)!={canon(d['name']) for d in distributions}:raise ValueError('Lock/provenance package sets differ')
    rows=[]
    for d in distributions:
        row=pins[canon(d['name'])]
        if row['version'] is not None and row['version']!=d['version']:raise ValueError('Version mismatch '+d['name'])
        row['version']=d['version'];row['installed_wheel_tags']=re.findall(r'^Tag: (.+)$',d['WHEEL'],re.M)
        row['installed_WHEEL_metadata_sha256']=d['WHEEL_sha256'];row['installed_METADATA_sha256']=d['METADATA_sha256']
        row['selection_status']='not_selected';rows.append(row)
    return {'schema_version':1,'platform':'Linux x86_64 CPython3.12 from installed provenance; abi3/pure-Python wheels allowed',
            'lock_sha256':digest(lock),'provenance_sha256':digest(provenance),'package_count':len(rows),'packages':sorted(rows,key=lambda r:r['name'])}


def wheel_tags(filename):
    py,abi,plat=filename[:-4].rsplit('-',3)[-3:]
    return set('-'.join(parts) for parts in itertools.product(py.split('.'),abi.split('.'),plat.split('.')))


def tags_match(filename, installed):
    actual=wheel_tags(filename);expected=set(installed)
    if actual==expected:return True
    # Some PyTorch wheels keep linux_x86_64 internally but are published under
    # manylinux filenames. Keep Python/ABI/architecture exact; verify both
    # installed metadata hashes against the archive after downloading.
    generic={re.sub(r'-manylinux_2_\d+_x86_64$', '-linux_x86_64', tag) for tag in actual}
    return generic==expected


class Links(html.parser.HTMLParser):
    def __init__(self):super().__init__();self.links=[]
    def handle_starttag(self,tag,attrs):
        if tag=='a':
            href=dict(attrs).get('href')
            if href:self.links.append(href)


def select_one(row):
    row=dict(row);candidates=[];metadata_sources=[];errors=[]
    if row['original_direct_url']:
        url=row['original_direct_url'];parts=urllib.parse.urlsplit(url)
        sha=urllib.parse.parse_qs(parts.fragment).get('sha256',[None])[0]
        if sha not in row['allowed_archive_sha256']:raise ValueError('Direct URL hash missing from lock')
        candidates=[{'url':urllib.parse.urlunsplit(parts._replace(fragment='')),'filename':urllib.parse.unquote(parts.path.rsplit('/',1)[-1]),'sha256':sha,'size_bytes':None,'source':'original_locked_direct_url'}]
    else:
        url='https://pypi.org/pypi/'+row['name']+'/'+urllib.parse.quote(row['version'],safe='')+'/json'
        try:
            raw=metadata_get(url);data=json.loads(raw);metadata_sources.append({'url':url,'sha256':hashlib.sha256(raw).hexdigest()})
            for item in data['urls']:
                filename=item['filename'];sha=item['digests']['sha256']
                if filename.endswith('.whl') and sha in row['allowed_archive_sha256'] and tags_match(filename,row['installed_wheel_tags']):
                    candidates.append({'url':item['url'],'filename':filename,'sha256':sha,'size_bytes':item['size'],'source':url})
        except Exception as exc:errors.append(type(exc).__name__+': '+str(exc))
        if not candidates:
            url='https://download.pytorch.org/whl/cu132/'+row['name']+'/'
            try:
                raw=metadata_get(url);metadata_sources.append({'url':url,'sha256':hashlib.sha256(raw).hexdigest()});links=Links();links.feed(raw.decode())
                for href in links.links:
                    full=urllib.parse.urljoin(url,href);parts=urllib.parse.urlsplit(full);filename=urllib.parse.unquote(parts.path.rsplit('/',1)[-1]);sha=urllib.parse.parse_qs(parts.fragment).get('sha256',[None])[0]
                    if filename.endswith('.whl') and sha in row['allowed_archive_sha256'] and tags_match(filename,row['installed_wheel_tags']):
                        candidates.append({'url':urllib.parse.urlunsplit(parts._replace(fragment='')),'filename':filename,'sha256':sha,'size_bytes':None,'source':url})
            except Exception as exc:errors.append(type(exc).__name__+': '+str(exc))
    unique={c['sha256']:c for c in candidates}
    row.update(metadata_sources=metadata_sources,candidates=list(unique.values()),metadata_errors=errors)
    row['selection_status']='selected_metadata_only' if len(unique)==1 else 'unresolved' if not unique else 'ambiguous'
    if len(unique)==1:row['selected']=next(iter(unique.values()))
    return row


def verify_wheel(path,row):
    selected=row['selected']
    if digest(path)!=selected['sha256']:raise ValueError('Wheel archive hash mismatch: '+path.name)
    if selected['sha256'] not in row['allowed_archive_sha256']:raise ValueError('Archive not authorized by original lock')
    metadata_checks={}
    with zipfile.ZipFile(path) as z:
        # Vendored dependencies may carry nested *.dist-info metadata. Only
        # this wheel's single top-level dist-info directory identifies it.
        top_dirs={name.split('/')[0] for name in z.namelist()
                  if len(name.split('/')) >= 2 and name.split('/')[0].endswith('.dist-info')}
        if len(top_dirs)!=1:raise ValueError('Expected exactly one top-level dist-info directory: '+path.name)
        top_dir=next(iter(top_dirs))
        identity=top_dir.removesuffix('.dist-info').rsplit('-',1)
        if len(identity)!=2 or canon(identity[0])!=canon(row['name']) or identity[1]!=row['version']:
            raise ValueError('Top-level dist-info package/version mismatch: '+path.name+' '+top_dir)
        for suffix,key in [('.dist-info/WHEEL','installed_WHEEL_metadata_sha256'),('.dist-info/METADATA','installed_METADATA_sha256')]:
            member=top_dir+'/'+suffix.rsplit('/',1)[-1]
            names=[n for n in z.namelist() if n==member]
            if len(names)!=1:raise ValueError('Ambiguous wheel metadata '+path.name)
            info=z.getinfo(names[0])
            if info.file_size>4*1024*1024:raise ValueError('Unexpected metadata size')
            raw=z.read(info)
            raw_sha256=hashlib.sha256(raw).hexdigest()
            # record_environment.py calls Distribution.read_text(filename), then
            # hashes content.encode(). PathDistribution.read_text uses UTF-8 text
            # I/O with universal newlines. Reproduce that exact text transform;
            # do not strip whitespace, parse/reformat fields, or relax archive hashes.
            with io.TextIOWrapper(io.BytesIO(raw),encoding='utf-8',newline=None) as stream:
                normalized_text=stream.read()
            text_sha256=hashlib.sha256(normalized_text.encode('utf-8')).hexdigest()
            if text_sha256!=row[key]:raise ValueError('Installed metadata text differs: '+path.name+' '+suffix)
            metadata_checks[suffix.rsplit('/',1)[-1]]={
                'member':names[0],'raw_sha256':raw_sha256,'text_sha256':text_sha256,
                'expected_installed_text_sha256':row[key],
                'match_mode':METADATA_MATCH_MODE,
                'raw_sha256_also_matches_expected':raw_sha256==row[key],
                'newline_normalization_changed_bytes':raw_sha256!=text_sha256,
            }
    return {'name':row['name'],'version':row['version'],'filename':path.name,'sha256':selected['sha256'],'bytes':path.stat().st_size,'source_url':selected['url'],'metadata_matches_installed':True,'metadata_match_mode':METADATA_MATCH_MODE,'metadata_checks':metadata_checks,'verifier_version':VERIFIER_VERSION}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=['inventory','select','fetch','verify'])
    p.add_argument('--lock',type=Path);p.add_argument('--provenance',type=Path);p.add_argument('--catalog',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--wheelhouse',type=Path);p.add_argument('--max-total-bytes',type=int,default=8*1024**3)
    args=p.parse_args()
    if args.mode=='inventory':write(args.output,inventory(args.lock,args.provenance));return
    data=json.loads(args.catalog.read_text())
    if args.mode=='select':
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:data['packages']=list(pool.map(select_one,data['packages']))
        data['all_selected']=all('selected' in r for r in data['packages']);write(args.output,data)
        print(json.dumps({'package_count':len(data['packages']),'selected':sum('selected' in r for r in data['packages']),'unresolved':[r['name'] for r in data['packages'] if 'selected' not in r]}));return
    if not all('selected' in row for row in data['packages']):raise ValueError('Resolve every package before downloading/restoring')
    args.wheelhouse.mkdir(parents=True,exist_ok=True);verified=[];total=0
    for row in data['packages']:
        selected=row['selected'];name=selected['filename']
        if Path(name).name!=name or not name.endswith('.whl'):raise ValueError('Unsafe wheel basename')
        path=args.wheelhouse/name
        if not path.exists() and args.mode=='fetch':
            if shutil.disk_usage(args.wheelhouse).free<512*1024**2:raise ValueError('Insufficient disk headroom')
            part=path.with_name(path.name+'.part')
            with urllib.request.urlopen(selected['url'],timeout=60) as response,part.open('xb') as target:
                while chunk:=response.read(8*1024*1024):
                    total+=len(chunk)
                    if total>args.max_total_bytes:raise ValueError('Download byte limit exceeded')
                    target.write(chunk)
            verify_wheel(part,row);part.rename(path)
        if not path.is_file():raise FileNotFoundError(path)
        verified.append(verify_wheel(path,row))
    data['archived_wheels']=verified;data['archive_complete']=len(verified)==data['package_count'];data['offline_restore_tested']=False
    data['verifier']={'version':VERIFIER_VERSION,'script_sha256':digest(Path(__file__)),
                      'metadata_match_mode':METADATA_MATCH_MODE,
                      'archive_hash_policy':'Exact selected archive SHA256 must be in the original lock',
                      'installed_raw_metadata_hashes_available_in_original_provenance':False}
    write(args.output,data)
    local_lock=args.output.with_name('offline.requirements.lock')
    local_lock.write_text(''.join(f"{r['name']}=={r['version']} --hash=sha256:{r['sha256']}\n" for r in verified),encoding='utf-8')
    print(json.dumps({'verified_wheels':len(verified),'offline_lock':str(local_lock),'offline_restore_tested':False}))


if __name__=='__main__':main()
