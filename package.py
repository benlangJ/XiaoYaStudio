"""Build using the extracted runtime and speech folders of the same release."""
from pathlib import Path
import hashlib,shutil,struct,sys,zipfile
ROOT=Path(__file__).resolve().parent
BUILD=ROOT/"build"
NAME="XiaoYaStudio-4.4.1-win64"
def append_code(payload):
    with zipfile.ZipFile(payload,"a",zipfile.ZIP_DEFLATED,compresslevel=2) as z:
        for pat in ("*.py","mind42/*.py","*.png","tap[012].wav","任务模型.npz","语料.txt","兴趣.json","*.md","start.cmd","templates/*.png","templates/默认互动.json","docs/*.png","requirements.txt","Scene.exe","Scene40.exe","Listen40.exe"):
            for file in sorted(ROOT.glob(pat)):
                if file.name.startswith(("test_","demo_","mask_")) or file.name=="package.py":continue
                z.write(file,file.relative_to(ROOT).as_posix())
def finish(payload,output):
    append_code(payload)
    digest=hashlib.sha256()
    with output.open("wb") as out, payload.open("rb") as blob:
        out.write((ROOT/"Setup.exe").read_bytes())
        while chunk:=blob.read(1024*1024):
            digest.update(chunk);out.write(chunk)
        out.write(struct.pack("<Q",payload.stat().st_size)+digest.digest())
    with output.open("rb") as f:sha=hashlib.file_digest(f,"sha256").hexdigest()
    output.with_suffix(".sha256").write_text(sha+"  "+output.name+"\n",encoding="ascii")
    print(output,output.stat().st_size,sha)
if __name__=="__main__":
    base=Path(sys.argv[1]).resolve()
    BUILD.mkdir(exist_ok=True)
    payload=BUILD/"runtime.zip"
    with zipfile.ZipFile(payload,"w",zipfile.ZIP_DEFLATED,compresslevel=2) as z:
        for folder in ("runtime","kokoro-int8-multi-lang-v1_1","sense43","vits-icefall-zh-aishell3"):
            if not (base/folder).is_dir():raise FileNotFoundError(folder)
            for f in sorted((base/folder).rglob("*")):
                if f.is_file() and "__pycache__" not in f.parts and f.suffix!=".pyc":
                    z.write(f,f.relative_to(base).as_posix())
    finish(payload,BUILD/(NAME+".exe"))
