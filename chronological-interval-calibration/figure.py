"""Evidence-only SVG showing temporal calibration coverage and interval-score tradeoffs."""
import csv,sys
from pathlib import Path
p=Path(sys.argv[1]);d=list(csv.DictReader(p.open()));r=[x for x in d if x['model']=='hgb' and x['delay']=='1' and x['level']=='90'];pol=['fixed','expanding','rolling','rolling_hour'];labels=['Fixed Jan–Feb','Expanding','Rolling 28d','Rolling 28d × hour'];colors=['#9ba8b9','#5983a8','#2d6595','#0b9d87']
svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 580" role="img" aria-labelledby="title info"><title id="title">Chronological bike-demand prediction intervals</title><desc id="info">Coverage by hour bin and interval score for 90 percent nominal HGB intervals on 7226 March to December 2012 observations.</desc><rect width="1120" height="580" fill="#ffffff"/>','<g font-family="Arial, sans-serif" fill="#172b3b">','<text x="28" y="44" font-size="27" font-weight="bold">Recency and time of day improve uncertainty calibration</text>','<text x="28" y="75" font-size="15">7,226 historical forecast hours · 90% nominal intervals · fixed point forecasts</text>','<text x="36" y="115" font-size="18" font-weight="bold">Coverage by hour bin</text>','<text x="620" y="115" font-size="18" font-weight="bold">Mean interval score (lower is better)</text>']
for v in (50,60,70,80,90,100):
 y=410-(v-50)*5;svg.append(f'<line x1="64" y1="{y}" x2="548" y2="{y}" stroke="#dfe5eb"/><text x="57" y="{y+4}" font-size="12" text-anchor="end">{v}%</text>')
for i in range(6):
 x=90+i*80;svg.append(f'<text x="{x}" y="432" font-size="12" text-anchor="middle">{4*i:02}–{4*i+3:02}</text>')
for policy,col in [('fixed',colors[0]),('rolling_hour',colors[-1])]:
 xy=[]
 for i in range(6):
  row=next(x for x in r if x['policy']==policy and x['stratum_type']=='hourbin' and int(x['stratum'])==i);v=float(row['coverage'])*100;xy.append((90+i*80,410-(v-50)*5))
 svg.append(f'<polyline points="{" ".join(f"{x},{y:.2f}" for x,y in xy)}" fill="none" stroke="{col}" stroke-width="3"/>')
 for x,y in xy:svg.append(f'<circle cx="{x}" cy="{y:.2f}" r="4.5" fill="{col}"/>')
svg.append('<line x1="64" y1="210" x2="548" y2="210" stroke="#d58e3b" stroke-dasharray="6 4" stroke-width="2"/><text x="548" y="204" font-size="11" fill="#a85d15" text-anchor="end">90% target</text>')
for i,(policy,label,col) in enumerate(zip(pol,labels,colors)):
 row=next(x for x in r if x['policy']==policy and x['stratum_type']=='all');v=float(row['mean_score']);y=153+68*i;svg.append(f'<text x="620" y="{y}" font-size="14">{label}</text><rect x="620" y="{y+9}" width="{v/500*423:.2f}" height="23" rx="3" fill="{col}"/><text x="{625+v/500*423:.2f}" y="{y+26}" font-size="13">{v:.1f}</text>')
svg.append('<rect x="65" y="460" width="16" height="13" fill="#9ba8b9"/><text x="87" y="472" font-size="13">Fixed Jan–Feb</text><rect x="246" y="460" width="16" height="13" fill="#0b9d87"/><text x="268" y="472" font-size="13">Rolling 28d × hour</text>')
svg.append('<text x="30" y="521" font-size="14">Fixed calibration severely undercovered 16:00–19:00; rolling hour-bin calibration improved coverage but widened evening ranges.</text><text x="30" y="548" font-size="13" fill="#536879">Source: UCI Bike Sharing (DOI 10.24432/C5W894), historical 2012 matched forecasts. Retrospective; no exchangeability guarantee.</text></g></svg>')
p.with_name('interval-calibration.svg').write_text('\n'.join(svg)+'\n')
