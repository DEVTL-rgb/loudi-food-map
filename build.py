"""Compile the self-contained map from the synthetic example only."""
import json
from src.engine import load, embed, document, BASE, LLM_TAGS

def compile_map():
    data=load("example.json")
    rows=data["rows"]
    offline={}
    for r in rows:
        if not r['active']: continue
        v=embed(document(r))
        offline[r['id']]={tag:round(float(v@embed(tag)),6) for tag in sorted(set(LLM_TAGS+['腊肉','鱼头','猪脚','涟源合菜','辣椒炒肉','小炒','甜点','嗦螺','排骨']))}
    data['affinity']=offline
    template=(BASE/'web/index.html').read_text(encoding='utf8')
    html=template.replace('/*STYLE*/',(BASE/'web/style.css').read_text(encoding='utf8')).replace('/*APP*/',(BASE/'web/app.js').read_text(encoding='utf8')).replace('/*DATA*/',json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('</','<\\/'))
    (BASE/'demo.html').write_text(html,encoding='utf8')

if __name__=='__main__':
    compile_map()
