"""Create a reproducibility manifest with SHA-256 hashes for a reference, .blend and render set."""
import argparse, hashlib, json, platform, sys
from pathlib import Path
from datetime import datetime, timezone

def sha256(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

def main():
    for stream in (sys.stdout, sys.stderr):
        getattr(stream, "reconfigure", lambda **_: None)(encoding="utf-8", errors="replace")
    ap=argparse.ArgumentParser()
    ap.add_argument("--reference",action="append",default=[])
    ap.add_argument("--blend")
    ap.add_argument("--render-dir")
    ap.add_argument("--report")
    ap.add_argument("--output",required=True)
    a=ap.parse_args(); files=[]
    for p in a.reference:
        q=Path(p).expanduser(); files.append({"role":"reference","path":str(q.resolve()),"exists":q.is_file(),"sha256":sha256(q) if q.is_file() else None})
    if a.blend:
        q=Path(a.blend).expanduser(); files.append({"role":"blend_project","path":str(q.resolve()),"exists":q.is_file(),"sha256":sha256(q) if q.is_file() else None})
    if a.render_dir:
        d=Path(a.render_dir);
        for q in sorted([*d.glob("ortho_*.png"),*d.glob("persp_*.png")]):
            files.append({"role":"render_candidate","path":str(q.resolve()),"exists":True,"sha256":sha256(q)})
    if a.report:
        q=Path(a.report); files.append({"role":"analysis_report","path":str(q.resolve()),"exists":q.is_file(),"sha256":sha256(q) if q.is_file() else None})
    payload={"schema_version":1,"created_utc":datetime.now(timezone.utc).isoformat(),"python":sys.version.split()[0],"platform":platform.platform(),"files":files,"missing_inputs":[x["path"] for x in files if not x["exists"]]}
    out=Path(a.output); out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"KOR_HOCA_MANIFEST_OK: {out.resolve()} ({len(files)} file entries)")
    return 2 if payload["missing_inputs"] else 0
if __name__=="__main__": raise SystemExit(main())
