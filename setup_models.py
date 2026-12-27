"""Install checksum-pinned local inference assets for Intel macOS."""
import hashlib
import os
import platform
import subprocess
import sys
from pathlib import Path
from local_llm import ROOT, SERVER

FILES={
 'smol.gguf':('bartowski/SmolLM2-135M-Instruct-GGUF/resolve/main/SmolLM2-135M-Instruct-Q4_K_M.gguf',
              '2e8040ceae7815abe0dcb3540b9995eaa1fa0d2ca9e797d0a635ae4433c68c2d'),
 'qwen.gguf':('Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf',
              '74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db')}


def checksum(p):
    digest=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):
            digest.update(chunk)
    return digest.hexdigest()


def fetch(url,p,digest):
    if p.exists() and checksum(p)==digest:return
    tmp=p.with_suffix('.tmp')
    subprocess.run(['curl','-fL','--retry','3',url,'-o',str(tmp)],check=True)
    if checksum(tmp)!=digest:raise ValueError(f'Checksum failed: {p}')
    tmp.replace(p)


if __name__=='__main__':
    folder=ROOT/'models'
    folder.mkdir(exist_ok=True)
    if not SERVER.exists():
        if sys.platform!='darwin' or platform.machine()!='x86_64' or os.getenv('LLAMA_SERVER'):
            sys.exit('Set LLAMA_SERVER to your llama-server executable (tested on b6000).')
        archive=folder/'llama.zip'
        fetch('https://github.com/ggml-org/llama.cpp/releases/download/b6000/llama-b6000-bin-macos-x64.zip',
              archive,'92f567fff113d254a1ec5640436ed7db3e97f329feea22d6a7217faa558d2002')
        subprocess.run(['unzip','-qo',str(archive),'-d',str(ROOT/'runtime')],check=True)
    for name,(remote,digest) in FILES.items():
        fetch('https://huggingface.co/'+remote,folder/name,digest)
