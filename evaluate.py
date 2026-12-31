"""Small synthetic regression set. No private data or generated responses are needed."""
from src.engine import load, recommend
CASES = [
    ('香菇鸡丝米粉', 20, 'DEMO01', ['米粉', '鸡肉']),
    ('酸辣土豆丝', 50, 'DEMO04', ['酸辣']),
    ('小米南瓜粥', 25, 'DEMO05', ['粥']),
    ('芝麻糯米团', 20, 'DEMO08', ['软糯']),
    ('青梅焖鸭', 40, 'DEMO09', ['鸭肉']),
    ('香葱豆腐', 45, 'DEMO09', ['豆腐']),
    ('蒜香鸡翅', 40, 'DEMO14', ['鸡肉']),
    ('奶茶和芋泥', 30, 'DEMO15', ['香甜']),
]
if __name__ == '__main__':
    rows=load('example.json')['rows']
    for method in ['price','keyword','bge','no_qwen','fusion','balanced']:
        top1=top3=0
        for query,limit,gold,tags in CASES:
            ranked=recommend(rows,query,limit,method=method,tags=tags)
            assert all(x['price']<=limit for x in ranked)
            ids=[x['id'] for x in ranked]
            assert gold in ids
            top1+=ids[0]==gold
            top3+=gold in ids[:3]
        print(method,'Top1',top1,'Top3',top3,'n',len(CASES))

