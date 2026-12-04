"""Sinh MlLists.kt (Android) từ chotto/ml/url_features.py. Dùng: python tools/gen_android_ml_lists.py"""
import json, sys
import pathlib, os
root = pathlib.Path(__file__).resolve().parent.parent
os.chdir(root)
sys.path.insert(0, str(root))
from chotto.ml import url_features as f
def k(s): return json.dumps(s, ensure_ascii=False).replace('$', '\\$')
def lst(name, items, kind="listOf"):
    out=f"    val {name} = {kind}(\n"; line="       "
    for x in items:
        t=" "+k(x)+","
        if len(line)+len(t)>118: out+=line+"\n"; line="       "
        line+=t
    return out+line+"\n    )\n"
def mp(name, d):
    out=f"    val {name} = mapOf(\n"; line="       "
    for a,b in d.items():
        t=f" {k(a)} to {b},"
        if len(line)+len(t)>118: out+=line+"\n"; line="       "
        line+=t
    return out+line+"\n    )\n"
src="package vn.chotto.app\n\n// Sinh từ chotto/ml/url_features.py (đừng sửa tay: lệch một mục là model nhận feature khác lúc train).\ninternal object MlLists {\n"
src+=f"    const val FEATURE_VERSION = {f.FEATURE_VERSION}\n    const val CHAR_VERSION = {f.CHAR_VERSION}\n    const val FEATURE_COUNT = {len(f.FEATURE_NAMES)}\n"
for n in ["MULTI_SUFFIXES","SUBDOMAIN_PLATFORMS","FORM_HOSTS","SHORTENERS","RISKY_TLDS","TOKEN_ONLY_BRANDS","NO_SCORE_HOSTS"]:
    src+=lst(n, sorted(getattr(f,n)), "setOf")
src+=mp("PATH_PLATFORMS", f.PATH_PLATFORMS)
for n in ["BRANDS","LURE_VI","LURE_EN","SUSP_EXT"]:
    src+=lst(n, list(getattr(f,n)))
tr=f._VI_TRANS
a="".join(chr(c) for c in tr); b="".join(chr(v) for v in tr.values())
src+=f"    const val VI_FROM = {k(a)}\n    const val VI_TO = {k(b)}\n}}\n"
pathlib.Path('platforms/android/app/src/main/java/vn/chotto/app/MlLists.kt').write_bytes(src.encode('utf-8'))
