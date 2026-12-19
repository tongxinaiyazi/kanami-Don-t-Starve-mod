"""Rebuild offline index using pypinyin 0.55 and local DST item names."""
from collections import defaultdict
from pathlib import Path
from importlib.metadata import distribution
import re, zipfile
from pypinyin import lazy_pinyin

out = Path(__file__).resolve().parents[1]/"mods/klbq_kanami/scripts/klbq_kanami/search_data.lua"
game = Path("E:/steam/steamapps/common/Don't Starve Together/data/databundles/scripts.zip")
groups = defaultdict(list)
for c in map(chr, range(0x4e00, 0xa000)):
    keys = lazy_pinyin(c, errors="ignore")
    if keys and keys[0].isascii():
        groups[keys[0]].append(c)
dist = distribution("pypinyin")
license_path = next(f for f in dist.files if f.name.startswith("LICENSE"))
with zipfile.ZipFile(game) as z:
    po = z.read("scripts/languages/chinese_s.po").decode().replace("\r","")
    book = z.read("scripts/screens/redux/scrapbookdata.lua").decode()
ids = set(re.findall(r'type="(?:item|food)", prefab="(\w+)"',book))
with out.open("w",encoding="utf8",newline="\n") as f:
    f.write("-- Generated with pypinyin 0.55.0\n--[[\n"+license_path.read_text()+"\n]]\nreturn { sounds={\n")
    for py,chars in sorted(groups.items()):
        f.write(f'["{py}"]="{"".join(chars)}",\n')
    f.write("}, aliases={\n")
    for id_,en,cn in re.findall(r'msgctxt "STRINGS.NAMES.(\w+)"\nmsgid "(.*?)"\nmsgstr "(.*)"',po):
        if id_.lower() in ids:
            f.write(f'["{id_.lower()}"]="{en} {cn}",\n')
    f.write("}}\n")
