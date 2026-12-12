"""Local extractive summary and EN/ZH translation."""
import io
import re
from functools import lru_cache

import numpy as np
from engine import need, ocr_lines
from mathocr import ROOT, session, tokenizer


def summarize(text,n):
    sentences=[s.strip() for s in re.split(r'(?<=[。！？!?])|(?<=\.)\s+|\n{2,}',text) if len(s.strip())>=8]
    need(sentences,'可用于摘要的文字太少。')
    tk=tokenizer('sentence')
    tk.enable_truncation(max_length=160)
    tk.enable_padding()
    model=session('sentence')
    emb=[]
    for i in range(0,len(sentences),16):
        inputs=tk.encode_batch(sentences[i:i+16])
        ids=np.array([v.ids for v in inputs],dtype='int64')
        mask=np.array([v.attention_mask for v in inputs],dtype='int64')
        hidden=model.run(None,{'input_ids':ids,'attention_mask':mask,'token_type_ids':np.zeros_like(ids)})[0]
        vec=(hidden*mask[:,:,None]).sum(axis=1)
        emb.append(vec/np.maximum(np.linalg.norm(vec,axis=1,keepdims=True),1e-8))
    matrix=np.vstack(emb)
    center=matrix.mean(axis=0)
    relevance=matrix@center/max(np.linalg.norm(center),1e-8)
    rank=relevance.copy()
    chosen=[]
    for _ in range(min(n,len(sentences))):
        i=int(rank.argmax())
        if rank[i]<-5:break
        chosen.append(i)
        rank=np.minimum(rank,relevance-.45*(matrix@matrix[i]))
        rank[matrix@matrix[i]>.96]=-10
        rank[i]=-10
    return '\n\n'.join('• '+sentences[i] for i in sorted(chosen))


@lru_cache(maxsize=2)
def load_translator(lang):
    import ctranslate2 as ct
    import sentencepiece as sp
    folder=ROOT/lang
    return (ct.Translator(str(folder/'model'),device='cpu',intra_threads=4),
            sp.SentencePieceProcessor(model_proto=(folder/'sentencepiece.model').read_bytes()))


def translate(text,lang):
    need(lang in ('en_zh','zh_en'),'请选择翻译方向。')
    model,sp=load_translator(lang)
    sentences=[s for s in re.split(r'(?<=[。！？!?])|(?<=\.)\s+|\n',text) if s.strip()]
    chunks=[]
    for s in sentences:
        tokens=sp.encode(s,out_type=str)
        chunks.extend(tokens[i:i+220] for i in range(0,len(tokens),220))
    output=model.translate_batch(chunks,beam_size=3,max_batch_size=12,max_decoding_length=430)
    return [sp.decode(x.hypotheses[0]).replace("▁"," ").strip() for x in output]


def process(tool,doc,ids,o):
    parts=[]
    for i in ids:
        p=doc[i]
        text=p.get_text(sort=True).strip() or '\n'.join(s for _,s in ocr_lines(p))
        parts.append(re.sub(r'(?<!\n)\n(?!\n)',' ',text))
    need(any(parts),'没有识别到可处理的文字。')
    if tool=='summary':
        return summarize('\n\n'.join(parts),int(o.get('count',6))).encode('utf-8-sig'),'txt'
    from docx import Document
    result=Document()
    for i,text in zip(ids,parts):
        result.add_heading(f'第 {i+1} 页',level=2)
        for line in translate(text,o.get('lang','en_zh')):
            result.add_paragraph(line)
    buf=io.BytesIO()
    result.save(buf)
    return buf.getvalue(),'docx'
