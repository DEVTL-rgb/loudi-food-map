"""Shared offline and live scoring. All facts come from the local, versioned data."""
from pathlib import Path
from functools import lru_cache
import json,re,math,unicodedata
import numpy as np
import onnxruntime as ort
BASE=Path(__file__).resolve().parents[1]
LLM_TAGS=['酸辣','麻辣','香辣','清淡','鲜香','香甜','咸香','软糯','酸爽','腊味','米粉','小吃','家常','海鲜','牛肉','鱼','豆腐','鸡肉','鸭肉','三合汤','粥','茶点']
def load(p):
    return json.loads((BASE/p).read_text(encoding="utf-8-sig"))
def dump(p,x):
    (BASE/p).write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')


# 中文单字、标点和英文 WordPiece。专用于本项目的短中文查询。
@lru_cache(maxsize=1)
def model():
    folder=BASE/'models'/'embed'
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=3
    session=ort.InferenceSession(str(folder/'model_quantized.onnx'),opt,providers=['CPUExecutionProvider'])
    vocab={t:i for i,t in enumerate((folder/'vocab.txt').read_text(encoding='utf8').splitlines())}
    return session,vocab

@lru_cache(maxsize=256)
def embed(text):
    session,vocab=model()
    ids=[vocab['[CLS]']]
    for w in re.findall(r'[\u3400-\u9fff]|[a-z0-9]+|[^\s]',unicodedata.normalize('NFKC',text).lower()):
        parts=[]
        i=0
        while i<len(w):
            for j in range(len(w),i,-1):
                key=('##' if i else '')+w[i:j]
                if key in vocab:
                    parts.append(vocab[key])
                    i=j
                    break
            else:
                parts=[vocab['[UNK]']]
                break
        ids.extend(parts)
    x=np.asarray([ids[:254]+[vocab['[SEP]']]],np.int64)
    h=session.run(None,dict(input_ids=x,attention_mask=np.ones_like(x),token_type_ids=np.zeros_like(x)))[0][0,0]
    return h/max(float(np.linalg.norm(h)),1e-9)

def document(r):
    return '、'.join(r['dishes'])+'。口味和品类有'+'、'.join(r['tags'])+'。'

def grams(text):
    return {s[i:i+2] for s in re.findall(r'[\u3400-\u9fff]+',text) for i in range(len(s)-1)}

def match(query,row):
    # Short names and dish fragments remain meaningful even when a model misses them.
    q=grams(query)
    alltext=' '.join(row['dishes']+row['tags']+[row['name']])
    hit=len(q & grams(alltext))
    if len(query)==1:
        return float(query in alltext)
    return hit/max(1,len(q))

def tokenscore(tags,row):
    return len(set(tags)&set(row['tags']))/max(len(set(tags)),1)

def recommend(rows,query,budget=80,district='',method='fusion',tags=None,excluded=(),verified_only=False):
    if budget<=0:
        return []
    tags=tags or []
    if re.search('不吃辣|不要辣|无辣|不能吃辣|不辣|忌辣',query):
        tags=['清淡']
        query='清淡 '+re.sub('不吃辣|不要辣|无辣|不能吃辣|不辣|忌辣','',query)
        excluded=tuple(excluded)+('辣','椒')
    items=[]
    for r in rows:
        if not r['active'] or r['cap']>budget or district and r['district']!=district:
            continue
        if verified_only and not r['verified']:
            continue
        if any(t and t in ' '.join(r['dishes']+r['tags']+[r['name']]) for t in excluded):
            continue
        if '清淡' in tags and excluded and '清淡' not in r['tags']:
            continue
        sem=float(np.dot(embed(query),embed(document(r)))) if query else .5
        lex=match(query,r)
        taste=tokenscore(tags,r)
        value=1-r['cap']/budget
        fusion=.45*sem+.30*lex+.10*taste+.15*value
        # 误差分析后增加的保守方案，预算先硬筛，价格和模型预测只弱调序。
        balanced=.80*sem+.16*lex+.02*taste+.02*value
        score={'balanced':balanced,'price':value,'keyword':lex,'bge':sem,'fusion':fusion,'no_qwen':fusion-.10*taste}[method]
        items.append(dict(id=r['id'],score=round(score,6),semantic=round(sem,5),
                          literal=round(lex,5),tag=round(taste,5),saving=round(value,5),price=r['cap']))
    return sorted(items,key=lambda r:(-r['score'],r['price'],r['id']))

