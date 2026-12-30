"""Combine the existing verified records with the complete audio inventory."""
import json
from functools import lru_cache
from pathlib import Path

def load_inventory(base):
    data = Path(base) / "data"
    release = data / "release_catalog.json"
    if release.is_file():
        return json.loads(release.read_text(encoding="utf-8"))
    research_file = data / "research_candidates.json"
    research = ({r["internal_id"]:r for r in json.loads(research_file.read_text(encoding="utf-8"))}
                if research_file.is_file() else {})
    primary = json.loads((data / "psmd_tracks.json").read_text(encoding="utf-8"))["records"]
    by_file = {r["internal_filename"].casefold(): r for r in primary}
    inventory = json.loads((data / "psmd_bgm_mapping.json").read_text(encoding="utf-8"))
    result = []
    for item in inventory:
        filename = item["internal_filename"]
        if filename.casefold() in by_file:
            result.append(by_file[filename.casefold()])
            continue
        stem = filename.removesuffix(".dspadpcm.bcstm") if filename.endswith(".dspadpcm.bcstm") else Path(filename).stem
        result.append({"internal_id":stem, "internal_name":stem, "internal_filename":filename,
                       "source_path":item.get("source_path",""), "title_ja":item.get("title_ja",""),
                       "title_en":item.get("title_en",""), "jukebox_number":None,
                       "status":item.get("verification_status","unverified"),
                       "evidence":item.get("evidence",""), "category":item.get("category","audio")})
    for r in result:
        if r["internal_name"] in research:
            r["research_candidate"] = True
            r["research_evidence"] = research[r["internal_name"]]
            r["status"] = "research"
    return result

@lru_cache(maxsize=8)
def title_table(base, language):
    path=Path(base)/"data"/"Language"/(language+".txt")
    result={}
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if "→" in line:
                name,title=line.split("→",1)
                result[Path(name.strip()).name.casefold()]=title.strip()
    return result

def resolve_title(record, language, base):
    """Use the supplied title tables and retain IDs for unverified entries."""
    if "display_titles" in record:
        return record["display_titles"].get(language) or record["internal_name"]
    if record.get("research_candidate"):
        return record["internal_name"]
    filename=record["internal_filename"].casefold()
    title=title_table(str(base),language).get(filename)
    if not title and record.get("status") in ("verified","estimated"):
        title=record.get("title_ja" if language=="jp" else "title_en")
    title=title or record["internal_name"]
    if language=="jp":
        title=title.replace("\u3000"," ").replace("!","！").replace("?","？")
        if "ルーレット" in title: title=title.replace("Ｖルーレット","Vルーレット")
    return title
