"""Optional local Japanese handwriting adapter for existing workshop text fields."""
from __future__ import annotations


def module_source() -> str:
    return r"""import {bindHandwriting} from "./vendor/pswb/js/handwriting.js";

// Convert the existing binary ink mask into one cropped, white-backed image.
// Nothing is fetched until the caller explicitly asks to recognise the glyph.
async function recognizeJapanese({ink,w,h,box}) {
  if (!(ink instanceof Uint8Array) || ![w,h,box?.x,box?.y,box?.width,box?.height].every(Number.isSafeInteger) ||
      w<1 || h<1 || w*h>4194304 || ink.length!==w*h || box.x<0 || box.y<0 ||
      box.width<1 || box.height<1 || box.x+box.width>w || box.y+box.height>h) throw new Error("invalid ink");
  const margin=12, side=Math.max(box.width,box.height)+2*margin;
  if(side>2048)throw new Error("ink too large");
  const image=new ImageData(side,side);image.data.fill(255);
  const xOffset=Math.floor((side-box.width)/2),yOffset=Math.floor((side-box.height)/2);
  for(let y=0;y<box.height;y++)for(let x=0;x<box.width;x++)if(ink[(box.y+y)*w+box.x+x]){
    const index=4*((y+yOffset)*side+x+xOffset);
    image.data[index]=image.data[index+1]=image.data[index+2]=0;
  }
  const {recognize}=await import("./vendor/kana-power-single/single.js");
  return recognize(image,{mode:"single"});
}
export function bindJapaneseHandwriting(panel,input,{isCurrent}={}) {
  return bindHandwriting(panel,input,recognizeJapanese,{isCurrent,validate:text=>text.length>0});
}
"""
