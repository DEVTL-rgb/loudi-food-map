"""下载 Qwen 官方 GGUF 和 llama.cpp Windows x64 CPU 版，校验后安装到项目内。"""
import hashlib
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

DEST = Path(__file__).resolve().parents[1] / "models" / "llm"
MODEL = "qwen2.5-0.5b-instruct-q4_k_m.gguf"
REVISION = "9217f5db79a29953eb74d5343926648285ec7e67"
MODEL_URLS = [
    f"https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/{REVISION}/{MODEL}",
    f"https://www.modelscope.cn/models/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/master/{MODEL}",
]
MODEL_HASH = "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db"
ARCHIVE = "llama-b6672-bin-win-cpu-x64.zip"
RUNTIME_URL = f"https://github.com/ggml-org/llama.cpp/releases/download/b6672/{ARCHIVE}"
RUNTIME_HASH = "67d99c30cea27f2523fc7bd49b2442302fa4d338f099d184d151003805d4f915"


def valid(path, expected):
    if not path.is_file():
        return False
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(2**20), b""):
            digest.update(block)
    return digest.hexdigest() == expected


def obtain(path, urls, expected):
    if valid(path, expected):
        print("校验通过", path.name)
        return
    tmp = path.with_suffix(path.suffix + ".part")
    if not valid(tmp, expected):
        for url in urls:
            print("正在下载", url, flush=True)
            try:
                if shutil.which("curl.exe"):
                    subprocess.run(["curl.exe", "-fLSs", "--connect-timeout", "25",
                                    "--max-time", "1200", url, "-o", str(tmp)], check=True)
                else:
                    with urlopen(url, timeout=90) as src, tmp.open("wb") as out:
                        shutil.copyfileobj(src, out, length=2**20)
                if valid(tmp, expected):
                    break
                print("文件校验失败", tmp.name)
            except (OSError, subprocess.CalledProcessError) as exc:
                print("下载失败", exc)
        else:
            raise RuntimeError(f"未取得校验通过的 {path.name}，请检查网络后重试。")
    tmp.replace(path)
    print("校验通过", path.name)


def install_runtime(archive):
    if not valid(archive, RUNTIME_HASH):
        raise RuntimeError("运行时 SHA-256 不符。")
    dest = DEST / "bin"
    dest.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive) as z:
        for name in z.namelist():
            # b6672 的发行包中，这些文件均位于 zip 根目录。
            if name.endswith(".dll") or name.startswith("LICENSE") or name == "llama-cli.exe":
                z.extract(name, dest)


def main():
    if sys.platform != "win32" or platform.machine().lower() not in ("amd64", "x86_64"):
        raise SystemExit("此安装脚本适用于 Windows x64。其他平台可自行安装 llama.cpp b6672，设置 LLAMA_CLI 指向可执行文件。")
    DEST.mkdir(parents=True, exist_ok=True)
    obtain(DEST / MODEL, MODEL_URLS, MODEL_HASH)
    archive = DEST / ARCHIVE
    if not all((DEST / "bin" / n).is_file() for n in ("llama-cli.exe", "llama.dll", "ggml.dll")):
        obtain(archive, [RUNTIME_URL], RUNTIME_HASH)
        install_runtime(archive)
        archive.unlink()
    subprocess.run([str(DEST / "bin" / "llama-cli.exe"), "--version"], check=True)
    print("安装完成。推理阶段仅访问本地文件。")


if __name__ == "__main__":
    main()
