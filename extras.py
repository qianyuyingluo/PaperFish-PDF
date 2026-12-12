from pathlib import Path
import requests,zipfile,concurrent.futures as cf
root=Path(__file__).resolve().parent/'models'
links={lang:'https://argos-net.com/v1/translate-'+lang+'-1_9.argosmodel' for lang in ['en_zh','zh_en']}
links.update({
'sentence.onnx':'https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2/resolve/main/onnx/model_quantized.onnx?download=true','sentence.json':'https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2/resolve/main/tokenizer.json?download=true'})
def fetch(entry):
    name,url=entry
    try:
        fn=root/name
        if name in ('zh_en','en_zh'):
            if all((fn/p).is_file() for p in ('sentencepiece.model','model/model.bin','model/config.json')):return
        elif fn.is_file():return
        r=requests.get(url,timeout=110)
        print(name,r.status_code,len(r.content),flush=True)
        r.raise_for_status()
        if name in ('zh_en','en_zh'):
            import io
            with zipfile.ZipFile(io.BytesIO(r.content)) as z:
                for file in z.namelist():
                    if file.endswith(('.model','model.bin','vocabulary.json','vocabulary.txt','config.json','LICENSE','README.md')):
                        rel=Path(*Path(file).parts[1:])
                        if '..' in rel.parts or rel.anchor:continue
                        target=fn/rel
                        target.parent.mkdir(exist_ok=True,parents=True)
                        target.write_bytes(z.read(file))
        else:fn.write_bytes(r.content)
    except Exception as e:
        raise RuntimeError('Download failed for '+name) from e

if __name__=='__main__':
    root.mkdir(exist_ok=True)
    with cf.ThreadPoolExecutor(4) as pool:
        list(pool.map(fetch,links.items()))
