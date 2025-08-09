# 文件：tools/cleanup_repo.py
import os, shutil, fnmatch, sys
ROOT = os.path.abspath(os.path.join(__file__, "..", ".."))

def rm(p):
    if os.path.isdir(p):
        shutil.rmtree(p, ignore_errors=True)
    elif os.path.isfile(p):
        try: os.remove(p)
        except: pass

# 1) __pycache__ / *.pyc
for dp, _, fs in os.walk(ROOT):
    if os.path.basename(dp) == "__pycache__":
        rm(dp)
    for f in fs:
        if f.endswith(".pyc"):
            rm(os.path.join(dp,f))

# 2) reports png
rep = os.path.join(ROOT,"reports")
if os.path.isdir(rep):
    for f in fnmatch.filter(os.listdir(rep), "*.png"):
        rm(os.path.join(rep,f))

# 3) strangers（如果有）
strangers = os.path.join(ROOT,"data","strangers")
if os.path.isdir(strangers):
    rm(strangers); os.makedirs(strangers, exist_ok=True)

print("清理完成。")
