# SPDX-License-Identifier: AGPL-3.0-or-later
# Génère les logos DaLoP IA (piste B) en SVG vectorisé (texte converti en tracés) et en PNG.
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
import cairosvg, os
from PIL import Image
import pathlib
OUT=str(pathlib.Path(__file__).resolve().parent)
# Police source (SIL OFL) : https://github.com/google/fonts/tree/main/ofl/spacegrotesk, à poser à côté de ce script
SRC=str(pathlib.Path(__file__).resolve().parent / "SpaceGrotesk[wght].ttf")
INK,IVORY,OCHRE,TERRA="#14161A","#F7F3EC","#F2B366","#C2410C"
def font(w):
    return instantiateVariableFont(TTFont(SRC),{"wght":w})
F700,F500=font(700),font(500)
def glyph_path(f,ch,x):
    gs=f.getGlyphSet(); name=f.getBestCmap()[ord(ch)]
    pen=SVGPathPen(gs); tp=TransformPen(pen,(1,0,0,-1,x,0)); gs[name].draw(tp)
    return pen.getCommands(), gs[name].width
def run(f,text,x):
    d=[]
    for ch in text:
        if ch==" ": x+=f["hmtx"]["space"][0]; continue
        p,w=glyph_path(f,ch,x); d.append(p); x+=w
    return " ".join(d), x
def wordmark(text_col,bar_col,ia_col,x0=0):
    parts=[]; x=x0
    d,x=run(F700,"DaL",x); parts.append(f'<path fill="{text_col}" d="{d}"/>')
    x+=30; parts.append(f'<rect x="{x}" y="-440" width="620" height="360" rx="180" fill="{bar_col}"/>'); x+=620+30
    d,x=run(F700,"P",x); parts.append(f'<path fill="{text_col}" d="{d}"/>')
    x+=250
    d,x=run(F500,"IA",x); parts.append(f'<path fill="{ia_col}" d="{d}"/>')
    return "".join(parts), x
def mark(dark=False, size=64, ox=0, oy=0, s=1.0):
    g=f'<g transform="translate({ox},{oy}) scale({s})">'
    if not dark:
        g+=f'<rect x="2" y="2" width="60" height="60" rx="14" fill="{INK}"/>'
        line=IVORY
    else:
        line=IVORY
    g+=f'<path d="M14 20 H50 M14 44 H40 M14 32 H20" stroke="{line}" stroke-width="4" stroke-linecap="round" fill="none"/>'
    g+=f'<rect x="25" y="27" width="26" height="10" rx="5" fill="{OCHRE}"/></g>'
    return g
def save(name,svg):
    open(f"{OUT}/{name}.svg","w").write(svg)
# signe seul
for dark in (False,True):
    n="signe-sombre" if dark else "signe"
    save(n,f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="DaLoP IA">{mark(dark)}</svg>')
# logo horizontal : signe 1263 unités, centré sur la hauteur de capitale (~700)
cap=700; ms=1263; gap=263
for variant,(tc,ia,dark) in {"logo":(INK,TERRA,False),"logo-sombre":(IVORY,OCHRE,True),"logo-noir":(INK,INK,False)}.items():
    wm,end=wordmark(tc,OCHRE if variant!="logo-noir" else INK,ia,x0=ms+gap)
    top=cap/2+ms/2; bottom=-(ms/2-cap/2)
    pad=60
    vb=f'{-pad} {-top-pad} {end+2*pad} {top-bottom+2*pad}'
    mk=mark(dark if variant!="logo-noir" else False, ox=0, oy=-top, s=ms/64)
    save(variant,f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" role="img" aria-label="DaLoP IA">{mk}{wm}</svg>')
# mot seul
wm,end=wordmark(INK,OCHRE,TERRA)
save("mot",f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-40 -760 {end+80} 1000" role="img" aria-label="DaLoP IA">{wm}</svg>')
# PNG
for n,w in [("signe",512),("signe-sombre",512),("logo",1600),("logo-sombre",1600),("logo-noir",1600),("mot",1200)]:
    cairosvg.svg2png(url=f"{OUT}/{n}.svg",write_to=f"{OUT}/{n}.png",output_width=w)
for s in (16,32,48,128):
    cairosvg.svg2png(url=f"{OUT}/signe.svg",write_to=f"{OUT}/signe-{s}.png",output_width=s,output_height=s)
Image.open(f"{OUT}/signe-48.png").save(f"{OUT}/favicon.ico",sizes=[(16,16),(32,32),(48,48)])
print(sorted(os.listdir(OUT)))
