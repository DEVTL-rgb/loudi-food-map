"""Local CLIP visual prompts. Photo is never used to infer a price or an address."""
from functools import lru_cache
from pathlib import Path
import io, json, re
import numpy as np
from PIL import Image, ImageOps
import onnxruntime as ort

DIR = Path(__file__).resolve().parents[1]/"models"/"clip"
PROMPTS = {
    "米粉":"a bowl of chinese rice noodles in broth",
    "三合汤":"a bowl of spicy chinese beef tripe soup with red chili oil",
    "豆腐":"white tofu cubes on a plate",
    "甜点":"small white steamed chinese rice cakes",
    "鸡肉":"a plate of steamed chicken pieces",
    "鸭肉":"a plate of roast duck",
    "鱼":"a plate of chinese steamed fish with peppers",
    "腊肉":"chinese smoked pork belly slices",
    "海鲜":"a plate of spicy crabs and shrimp",
    "粥":"a bowl of rice porridge",
    "小炒":"stir fried pork and green peppers",
    "其他":"a photo of a street or a landscape without food"
}

def norm(a):
    return a / np.maximum(1e-9, np.linalg.norm(a,axis=-1,keepdims=True))

@lru_cache(None)
def session(which):
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=3
    return ort.InferenceSession(str(DIR/(which+"_model_quantized.onnx")),opt,providers=["CPUExecutionProvider"])

@lru_cache(None)
def labels():
    # ASCII-only fixed English prompts. Merge the BPE pairs in tokenizer rank order.
    t=json.loads((DIR/"tokenizer.json").read_text(encoding="utf8"))["model"]
    vocab=t["vocab"]
    ranks={tuple(s.split()):i for i,s in enumerate(t['merges'])}
    def encode(text):
        assert re.fullmatch('[a-z ]+',text)
        ids=[vocab["<|startoftext|>"]]
        for word in text.split():
            seq=list(word)
            seq[-1]+='</w>'
            while len(seq)>1:
                pairs=list(zip(seq,seq[1:]))
                pair=min(pairs,key=lambda p:ranks.get(p,10**8))
                if pair not in ranks:
                    break
                i=pairs.index(pair)
                seq[i:i+2]=[''.join(pair)]
            ids.extend(vocab[x] for x in seq)
        return np.array([ids+[vocab["<|endoftext|>"]]],dtype=np.int64)
    return norm(np.concatenate([session('text').run(None,{"input_ids":encode(s)})[0]
                                 for s in PROMPTS.values()]))

def recognize(buf):
    with Image.open(io.BytesIO(buf)) as im:
        if im.width*im.height>20000000:
            raise ValueError("图片过大，请换用小于 2000 万像素的图片")
        im=ImageOps.exif_transpose(im).convert("RGB")
        im=ImageOps.fit(im,(224,224),method=Image.Resampling.BICUBIC)
        x=(np.asarray(im)/255.0-[.48145466,.4578275,.40821073])/[.26862954,.26130258,.27577711]
        x=x.transpose(2,0,1)[None].astype('float32')
    v=norm(session("vision").run(None,{"pixel_values":x})[0])
    sims=(labels()@v.T)[:,0]
    return sorted([dict(tag=k,similarity=round(float(s),5)) for k,s in zip(PROMPTS,sims)],
                  key=lambda x:-x['similarity'])[:3]

