"""Verify API authentication without printing or persisting credential values."""
import argparse
import json
import os
from pathlib import Path
import urllib.error
import urllib.request

parser=argparse.ArgumentParser()
parser.add_argument('--base-url',required=True)
parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args()
key=os.environ['VLLM_API_KEY']
results=[]
for label,value,expected in [('missing',None,401),('wrong','invalid-test-credential',401),('valid',key,200)]:
    headers={'Authorization':'Bearer '+value} if value else {}
    request=urllib.request.Request(args.base_url.rstrip('/')+'/v1/models',headers=headers)
    try:
        with urllib.request.urlopen(request,timeout=10) as response:
            status=response.status
    except urllib.error.HTTPError as error:
        status=error.code
    results.append({'credential_case':label,'status':status,'expected':expected,'pass':status==expected})
result={'checks':results,'pass':all(item['pass'] for item in results)}
args.output.write_text(json.dumps(result,indent=2))
print(json.dumps(result))
raise SystemExit(0 if result['pass'] else 1)
