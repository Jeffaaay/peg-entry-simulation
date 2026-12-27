"""Rebuild all figures from the simulation summary. No external images."""
import json
from pathlib import Path
import subprocess

from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

for suffix, style in [("", "Regular"), ("B", "Bold")]:
    filename = subprocess.check_output(
        ["fc-match", "-f", "%{file}", "Liberation Sans:style="+style], text=True)
    pdfmetrics.registerFont(TTFont("Label"+suffix, filename))

ROOT = Path(__file__).resolve().parent
FIG = ROOT / "figures"
S = json.loads((ROOT/"results/summary.json").read_text())
INK, MUTED, GRID = "#142E42", "#435E72", "#D4DFE5"
TEAL, RED, BLUE, PURPLE = "#00796D", "#C64821", "#2353A2", "#854696"


def start(name, h):
    global c
    FIG.mkdir(exist_ok=True)
    c = Canvas(str(FIG/(name+".pdf")), pagesize=(600,h), invariant=1)
    c.setAuthor("Simulation study")
    c.setTitle(name.replace("-", " ").title())
    c.setLineJoin(1)


def finish(name):
    c.save()
    subprocess.run(["pdftoppm", "-png", "-singlefile", "-scale-to", "1440",
                    str(FIG/(name+".pdf")), str(FIG/name)], check=True)


def text(x,y,value,size=10,color=INK,align="left",bold=False):
    c.setFont("LabelB" if bold else "Label", size)
    c.setFillColor(HexColor(color))
    {"left":c.drawString,"right":c.drawRightString,"mid":c.drawCentredString}[align](x,y,str(value))


def line(x,y,x1,y1,color=GRID,width=.7,dash=()):
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(width)
    c.setDash(dash)
    c.line(x,y,x1,y1)
    c.setDash([])


def marker(x, y, color, kind="circle", r=2.6):
    c.setFillColor(HexColor(color))
    if kind == "circle":
        c.circle(x,y,r,fill=1,stroke=0)
    elif kind == "square":
        c.rect(x-r,y-r,2*r,2*r,fill=1,stroke=0)
    else:
        path=c.beginPath()
        path.moveTo(x,y+r*1.45)
        path.lineTo(x+r*1.3,y-r)
        path.lineTo(x-r*1.3,y-r)
        path.close()
        c.drawPath(path, fill=1,stroke=0)


def track(points, color, kind, every=1, dash=()):
    p=c.beginPath()
    p.moveTo(*points[0])
    for xy in points[1:]:
        p.lineTo(*xy)
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(1.9)
    c.setDash(dash)
    c.drawPath(p)
    c.setDash([])
    for xy in points[::every]:
        marker(*xy,color,kind)


def examples():
    start("entry", 246)
    text(4,231,"A    Alignment at two instants",12,bold=True)
    text(313,231,"B    Simulated insertion depth",12,bold=True)
    text(95,208,"Last reading",10.5,INK,"mid",True)
    text(222,208,"At the rim",10.5,INK,"mid",True)
    text(95,195,"-20 ms / noisy",9.7,MUTED,"mid")
    text(222,195,"+50 ms / true",9.7,MUTED,"mid")
    for j,(row,col,shape) in enumerate(zip(S["examples"],[TEAL,RED],["circle","square"])):
        y=150-86*j
        text(2,y+4,"Run "+str(row["id"]),9.8,col,"left",True)
        text(2,y-10,["Pass","Miss"][j],9.5,col)
        for cx,point in zip((95,222),(row["obs"][8],row["xyz"][15])):
            x0,y0=point[:2]
            c.setLineWidth(.75)
            c.setFillColor(HexColor("#DDE6EC"))
            c.rect(cx-37,y-37,74,74,fill=1,stroke=0)
            c.setFillColor(HexColor("#FFFFFF"))
            c.setStrokeColor(HexColor(INK))
            c.rect(cx-27,y-27,54,54,fill=1,stroke=1)
            line(cx-27,y,cx+27,y,GRID,.5,(2,2))
            line(cx,y-27,cx,y+27,GRID,.5,(2,2))
            c.setStrokeColor(HexColor(col))
            c.setFillColor(HexColor(["#C5EBE5","#FBDACD"][j]))
            c.setLineWidth(1.4)
            c.rect(cx+x0*9-18,y+y0*9-18,36,36,fill=1,stroke=1)
            marker(cx+x0*9,y+y0*9,col,shape,2.2)
        line(149,y,166,y,MUTED,1)
        line(162,y+3,166,y,MUTED,1)
        line(162,y-3,166,y,MUTED,1)
    text(4,6,"Top view     4 mm plug  /  6 mm opening",10,MUTED)
    line(289,25,289,218,GRID)
    X=lambda t: 345+t*226/250
    Y=lambda z: 46+(z+2)*17.0
    text(314,204,"Depth below rim (mm)",10,MUTED)
    for v in (-2,0,2,4,6):
        line(X(0),Y(v),X(250),Y(v),MUTED if v==0 else GRID)
        text(337,Y(v)-3,v,9.5,MUTED,"right")
    for t in (0,50,100,150,200,250):
        text(X(t),30,t,9.5,MUTED,"mid")
    line(X(50),Y(-2),X(50),Y(6.35),MUTED,.7,(2,2))
    line(X(0),Y(3.5),X(250),Y(3.5),MUTED,.9,(4,3))
    text(398,Y(3.5)-12,"3.5 mm cutoff",9.5,MUTED)
    for i,(row,col,shape) in enumerate(zip(S["examples"],[TEAL,RED],["circle","square"])):
        pts=[(X(10*j),Y(v[2])) for j,v in enumerate(row["xyz"][10:])]
        track(pts,col,shape,5)
        text(570,pts[-1][1]+7,"Run %d"%row["id"],10,col,"right",True)
    text(457,6,"Time after descent begins (ms)",10,MUTED,"mid")
    finish("entry")


def budgets():
    start("transfer", 223)
    styles=[("dwell","Window max",MUTED,"square",(2,2)),
            ("learned","Fit at 40 N/m",RED,"circle",()),
            ("pooled","Pooled fit",BLUE,"triangle",(5,2)),
            ("refit","Fit at test stiffness",TEAL,"square",())]
    for (key,label,col,shape,dash),x in zip(styles,(12,160,307,438)):
        line(x,211,x+20,211,col,2,dash)
        marker(x+10,211,col,shape)
        text(x+27,207,label,10.6,INK,bold=True)
    for i,(name,k) in enumerate([("nominal",40),("stiff",90)]):
        data=S["test"][name]["lag_ms"]["20"]
        x0=36+301*i
        text(x0-30,181,("A" if i==0 else "B")+"    Testing at %d N/m"%k,12,bold=True)
        text(x0-30,165,"Misses among selected trials (%)",10,MUTED)
        X=lambda v: x0+(v-10)*242/90
        Y=lambda v: 38+v*1.47
        for v in (0,20,40,60,80):
            line(X(10),Y(v),X(100),Y(v))
            text(x0-7,Y(v)-3,v,9.6,MUTED,"right")
        for v in (10,30,50,70,90,100):
            text(X(v),23,v,9.6,MUTED,"mid")
        line(X(50),Y(0),X(50),Y(80),MUTED,.8,(3,3))
        for key,_,col,shape,dash in styles:
            if i==0 and key=="refit":
                continue
            pts=[(X(p),Y(data[key]["budget"][str(p)]["miss_pct"])) for p in range(10,101,10)]
            track(pts,col,shape,1,dash)
        text(x0+121,5,"Selected fraction (%)",10,MUTED,"mid")
    finish("transfer")


def table():
    lines=[]
    for key, label in [("latest","Last sample"),("dwell","Window max"),("linear","Linear trend"),
                       ("learned","Fit at 40 N/m"),("pooled","Pooled fit"),("refit","Fit at test stiffness")]:
        cells=[label]
        for test in S["test"].values():
            r=test["lag_ms"]["20"][key]["budget"]["50"]
            cells.append(f'{r["miss"]} ({r["miss_pct"]:.1f})')
        lines.append(" & ".join(cells)+r" \\")
    (ROOT/"results/table.tex").write_text("\n".join(lines)+"\n")


if __name__=="__main__":
    examples()
    budgets()
    table()
