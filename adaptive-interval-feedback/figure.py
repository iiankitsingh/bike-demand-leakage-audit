"""Generate a static evidence chart using only saved summary records."""
import csv
import sys
from html import escape
from pathlib import Path

def figure(source, output):
    with open(source,newline="") as f:
        rows=[r for r in csv.DictReader(f) if r["model"]=="calendar_lags_expanding" and r["nominal_alpha"]=="0.1" and r["delay"]=="1" and r["stratum"]=="group"]
    values={(r["policy"],r["value"]):float(r["coverage"])*100 for r in rows}
    W,H=1100,620;left,top=170,92;plotw=870;step=35
    x=lambda v:left+(v-60)/40*plotw
    lines=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">','<rect width="100%" height="100%" fill="white"/>',
        '<g font-family="Arial, sans-serif" fill="#17263b">',
        '<text x="40" y="35" font-size="25" font-weight="bold">Where coverage improved: group-adaptive calibration</text>',
        '<text x="40" y="60" font-size="15">Historical HGB forecast • 90% nominal • 1-hour label release • 7,226 observations</text>']
    for k in range(60,101,10):
        lines.append(f'<line x1="{x(k)}" x2="{x(k)}" y1="82" y2="515" stroke="{("#3a4659" if k==90 else "#dce3ec")}" stroke-dasharray="{("5 4" if k==90 else "none")}"/><text x="{x(k)}" y="534" font-size="13" text-anchor="middle">{k}%</text>')
    for work in (0,1):
        for h in range(6):
            y=top+(work*6+h)*step+4;g=f"{work}:{h}";a=values["fixed",g];b=values["adaptive_group",g]
            label=f"{'Non-work' if work==0 else 'Work'} {4*h:02d}:00–{4*h+3:02d}:59"
            lines.append(f'<text x="{left-10}" y="{y+5}" font-size="13" text-anchor="end">{escape(label)}</text><line x1="{x(a)}" y1="{y}" x2="{x(b)}" y2="{y}" stroke="#90a6b9" stroke-width="3"/><circle cx="{x(a)}" cy="{y}" r="5.5" fill="#d55a48"/><circle cx="{x(b)}" cy="{y}" r="5.5" fill="#087d96"/>')
    for cx,color,label in [(60,"#d55a48","Fixed rolling hour-bin"),(340,"#087d96","Grouped feedback")]:
        lines.append(f'<circle cx="{cx}" cy="561" r="6" fill="{color}"/><text x="{cx+14}" y="566" font-size="15">{label}</text>')
    lines.append('<text x="40" y="600" font-size="13" fill="#516171">Source: UCI Bike Sharing, 2012. Descriptive historical coverage, not a guaranteed future coverage level.</text></g></svg>')
    Path(output).write_text("\n".join(lines)+"\n")
if __name__=="__main__":figure(sys.argv[1],sys.argv[2])
