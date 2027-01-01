#!/usr/bin/env python3
"""Kör Hoca preflight checker. No files are modified except optional JSON output."""
import argparse, importlib.metadata, json, shutil, subprocess, sys
from pathlib import Path


def main():
    for stream in (sys.stdout, sys.stderr):
        getattr(stream, "reconfigure", lambda **_: None)(encoding="utf-8", errors="replace")
    ap=argparse.ArgumentParser(description="Check Kör Hoca runtime prerequisites")
    ap.add_argument("--reference")
    ap.add_argument("--blend")
    ap.add_argument("--blender", default="blender")
    ap.add_argument("--output-json")
    args=ap.parse_args()
    root=Path(__file__).resolve().parents[1]
    checks=[]
    def add(name, ok, detail, required=True):
        checks.append({"name":name,"ok":bool(ok),"detail":str(detail),"required":required})
    add("python",sys.version_info >= (3,9),sys.version.split()[0]+" (3.9+ recommended)")
    for package in ("numpy","opencv-python-headless"):
        try:
            version=importlib.metadata.version(package)
            add(package,True,version)
        except importlib.metadata.PackageNotFoundError:
            # OpenCV's import distribution may be opencv-python; report as missing if neither exists.
            alt="opencv-python" if package=="opencv-python-headless" else None
            try:
                version=importlib.metadata.version(alt) if alt else None
                add(package,True,f"{version} (opencv-python distribution)")
            except Exception:
                add(package,False,"not installed")
    manifest=root.parents[1]/".claude-plugin"/"plugin.json"
    if manifest.is_file():  # absent when only the skill folder is loaded (claude.ai chat)
        try:
            data=json.loads(manifest.read_text(encoding="utf-8"))
            add("plugin_manifest",bool(data.get("name") and data.get("version")),f"{data.get('name')} {data.get('version')}")
        except Exception as exc: add("plugin_manifest",False,exc)
    config=root/"kor-hoca.config.json"
    try:
        cfg=json.loads(config.read_text(encoding="utf-8"))
        required={"schema_version","render","review","comparison","paths","report"}
        add("project_config",required.issubset(cfg) and cfg.get("schema_version")==2,
            f"schema_version={cfg.get('schema_version')}; keys={len(cfg)}")
    except Exception as exc: add("project_config",False,exc)
    if args.reference:
        p=Path(args.reference).expanduser()
        add("reference_image",p.is_file(),p.resolve() if p.exists() else f"not found: {p}")
    if args.blend:
        p=Path(args.blend).expanduser()
        add("blend_file",p.is_file(),p.resolve() if p.exists() else f"not found: {p}")
    blender=shutil.which(args.blender)
    if blender:
        try:
            r=subprocess.run([blender,"--version"],capture_output=True,text=True,timeout=12,check=False)
            first=(r.stdout or r.stderr).splitlines()[0] if (r.stdout or r.stderr) else "version unavailable"
            add("blender_cli",r.returncode==0,first,required=False)
        except Exception as exc: add("blender_cli",False,exc,required=False)
    else: add("blender_cli",False,"not found on PATH; configure Blender MCP if used",required=False)
    payload={"ok":all(x["ok"] for x in checks if x["required"]),"checks":checks}
    print(json.dumps(payload,ensure_ascii=False,indent=2))
    if args.output_json: Path(args.output_json).write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return 0 if payload["ok"] else 2
if __name__=="__main__": raise SystemExit(main())
