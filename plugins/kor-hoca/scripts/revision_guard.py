"""Flag score regressions between two Kör Hoca JSON reports."""
import sys
import argparse,json
from pathlib import Path

def main():
    for stream in (sys.stdout, sys.stderr):
        getattr(stream, "reconfigure", lambda **_: None)(encoding="utf-8", errors="replace")
    ap=argparse.ArgumentParser(); ap.add_argument("--previous",required=True); ap.add_argument("--current",required=True)
    ap.add_argument("--threshold",type=float,default=2.0); ap.add_argument("--output")
    a=ap.parse_args(); old=json.loads(Path(a.previous).read_text(encoding="utf-8")); new=json.loads(Path(a.current).read_text(encoding="utf-8"))
    oldm=old.get("best_metrics",{}); newm=new.get("best_metrics",{})
    key="similarity_score" if old.get("score_formula")==new.get("score_formula") else "legacy_similarity_score"
    oldscore=float(oldm.get(key,oldm.get("similarity_score",0))); newscore=float(newm.get(key,newm.get("similarity_score",0))); delta=newscore-oldscore
    payload={"previous_round":old.get("round"),"current_round":new.get("round"),"previous_score":oldscore,"current_score":newscore,
      "delta":delta,"score_compared":key,"threshold":a.threshold,"regression":delta < -abs(a.threshold),
      "metric_deltas":{k:float(newm.get(k,0))-float(oldm.get(k,0)) for k in ("iou","dice","contour_f1","bbox_aspect_similarity") if k in oldm and k in newm}}
    text=json.dumps(payload,ensure_ascii=False,indent=2); print(text)
    if a.output: Path(a.output).write_text(text+"\n",encoding="utf-8")
    return 3 if payload["regression"] else 0
if __name__=="__main__": raise SystemExit(main())
