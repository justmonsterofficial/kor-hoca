"""Build a labeled contact sheet from ortho_*.png and persp_*.png Blender renders."""
import argparse, math
from pathlib import Path
import cv2
import numpy as np
from io_utils import read_image, write_image, utf8_console

def main():
    utf8_console()
    ap=argparse.ArgumentParser()
    ap.add_argument("--render-dir",required=True); ap.add_argument("--output",required=True)
    ap.add_argument("--columns",type=int,default=6); ap.add_argument("--thumb-width",type=int,default=220)
    args=ap.parse_args(); src=Path(args.render_dir)
    files=sorted([*src.glob("ortho_*.png"),*src.glob("persp_*.png")])
    if not files: raise SystemExit("No ortho_*.png or persp_*.png files found")
    thumbs=[]; label_h=28; pad=8; cell_w=args.thumb_width; cell_h=int(cell_w*.78)+label_h
    for f in files:
        im=read_image(f,cv2.IMREAD_UNCHANGED)
        if im is None: continue
        if im.ndim==3 and im.shape[2]==4:
            bg=np.full(im.shape[:2]+(3,),245,np.uint8); a=im[:,:,3:4].astype(np.float32)/255
            bg=(im[:,:,:3]*a+bg*(1-a)).astype(np.uint8); im=bg
        elif im.ndim==2: im=cv2.cvtColor(im,cv2.COLOR_GRAY2BGR)
        else: im=im[:,:,:3]
        h,w=im.shape[:2]; scale=min(cell_w/w,(cell_h-label_h)/h)
        im=cv2.resize(im,(max(1,int(w*scale)),max(1,int(h*scale))))
        tile=np.full((cell_h,cell_w,3),250,np.uint8); y=(cell_h-label_h-im.shape[0])//2
        x=(cell_w-im.shape[1])//2; tile[y:y+im.shape[0],x:x+im.shape[1]]=im
        cv2.putText(tile,f.name[:32],(5,cell_h-8),cv2.FONT_HERSHEY_SIMPLEX,.38,(20,20,20),1,cv2.LINE_AA)
        thumbs.append(tile)
    cols=max(1,args.columns); rows=math.ceil(len(thumbs)/cols)
    sheet=np.full((rows*cell_h+(rows+1)*pad,cols*cell_w+(cols+1)*pad,3),225,np.uint8)
    for i,tile in enumerate(thumbs):
        y=pad+(i//cols)*(cell_h+pad); x=pad+(i%cols)*(cell_w+pad); sheet[y:y+cell_h,x:x+cell_w]=tile
    out=Path(args.output); out.parent.mkdir(parents=True,exist_ok=True)
    write_image(out, sheet); print(f"KOR_HOCA_CONTACT_SHEET_OK: {out.resolve()} ({len(thumbs)} views)")
if __name__=="__main__": main()
