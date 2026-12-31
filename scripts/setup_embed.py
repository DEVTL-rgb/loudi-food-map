"""Download the pinned, quantized Chinese BGE model for local inference."""
from pathlib import Path
import hashlib, urllib.request, shutil

OUT = Path(__file__).resolve().parents[1] / "models" / "embed"
REVISION = '75c43b069aac4d136ba6bc1122f995fedcfd2781'
FILES = {
    'onnx/model_quantized.onnx': (24010842, '15b717c382bcb518ba457b93ea6850ede7f4f1cd8937454aa06972366cd19bcc'),
    'vocab.txt': (109540, 'ca4f9781030019ab9b253c6dcb8c7878b6dc87a5'),
}

def valid(p, size, digest):
    if not p.exists() or p.stat().st_size != size:
        return False
    content = p.read_bytes()
    if len(digest) == 40:
        return hashlib.sha1(f"blob {size}\0".encode()+content).hexdigest() == digest
    return hashlib.sha256(content).hexdigest() == digest

def setup(repo='Xenova/bge-small-zh-v1.5', target=OUT, revision=REVISION, files=FILES):
    target.mkdir(parents=True,exist_ok=True)
    for path, (n,h) in files.items():
        f = target / Path(path).name
        if not valid(f,n,h):
            temp = f.with_suffix('.part')
            for site in ('huggingface.co','hf-mirror.com'):
                for rev in (revision,'main'):
                    try:
                        url = f'https://{site}/{repo}/resolve/{rev}/{path}'
                        with urllib.request.urlopen(url, timeout=75) as response, temp.open('wb') as handle:
                            shutil.copyfileobj(response, handle)
                        if valid(temp,n,h):
                            temp.replace(f)
                            break
                    except OSError as e:
                        print(site, str(e)[:120])
                if valid(f,n,h):
                    break
            else:
                raise RuntimeError('下载或文件校验失败 '+path)
        print(f.name,'OK',n)
if __name__ == '__main__':
    setup()

