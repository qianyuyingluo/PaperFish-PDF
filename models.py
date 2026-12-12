from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import requests, hashlib, time

root=Path(__file__).parent / "models"
root.mkdir(exist_ok=True)
def get(item):
    url, name, sha = item
    dest=root/name
    if dest.exists() and (not sha or hashlib.sha256(dest.read_bytes()).hexdigest()==sha):
        return
    for i in range(4):
        try:
            r=requests.get(url+'?download=true&x='+str(time.time()),timeout=75)
            r.raise_for_status()
            if sha and hashlib.sha256(r.content).hexdigest()!=sha: raise ValueError('file hash mismatch')
            dest.write_bytes(r.content)
            print(name,len(r.content),flush=True)
            return
        except Exception as e:print(name,type(e),str(e)[:90],flush=True)
    raise ValueError(name)

if __name__=='__main__':
    todo=[]
    for name in ['pix2text-mfr-1.5','pix2text-mfd-1.5']:
        repo='breezedeus/'+name
        info=requests.get('https://huggingface.co/api/models/'+repo+'?blobs=true',timeout=20).json()
        for entry in info['siblings']:
            file=entry['rfilename']
            if file.endswith(('.json','.yaml','.onnx')):
                todo.append(('https://huggingface.co/'+repo+'/resolve/'+info['sha']+'/'+file,file,entry.get('lfs',{}).get('sha256')))
    list(ThreadPoolExecutor(6).map(get,todo))
