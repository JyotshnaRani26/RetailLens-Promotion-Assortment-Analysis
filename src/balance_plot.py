"""Plot pre-period balance only. No household data are needed."""
import json
import hashlib
import os
from pathlib import Path
import pandas as pd
import numpy as np
from xml.etree import ElementTree


def draw(folder):
    m=pd.read_csv(folder/'comparisons.csv')
    diag=pd.read_csv(folder/'balance.csv')
    rows=m[(m.method=='same_store')&(m.pairs>=30)]
    assert len(rows)==6
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1240" height="1150" role="img">',
         '<title>Balance before and after matching</title>',
         '<rect width="100%" height="100%" fill="#0B1220"/><g font-family="Segoe UI, sans-serif" fill="#F1F5F9">',
         '<text x="36" y="44" font-size="26">How similar were the matched households?</text>',
         '<text x="36" y="78">Absolute standardized mean differences · 30 or more same-store pairs · smaller is better</text>',
         '<text x="36" y="108" fill="#7B9CF5">○ Before</text><text x="150" y="108" fill="#54D6C7">● After</text>',
         '<text x="250" y="108" fill="#E9B65D">Dashed line at 0.10</text>']
    for i,r in enumerate(rows.itertuples()):
        z=diag[(diag.campaign==r.campaign)&(diag.method=='same_store')]
        assert len(z)==8 and np.isclose(z.smd_after.abs().max(),r.max_after)
        x=26+(i%2)*606
        y=135+(i//2)*334
        svg.extend([f'<g transform="translate({x},{y})"><rect width="584" height="318" fill="#142238" rx="12"/>',
                    f'<text x="18" y="30" font-size="18">Campaign {r.campaign} · {r.pairs} pairs · {r.retention:.1%} retained</text>',
                    '<path d="M208 48 V281" stroke="#E9B65D" stroke-dasharray="5 4"/>'])
        for t in [0,.5,1,1.4]:
            svg.append(f'<text x="{180+280*t}" y="303" text-anchor="middle" fill="#94A3B8">{t}</text>')
        for j,k in enumerate(z.itertuples()):
            old=180+280*abs(k.smd_before)
            new=180+280*abs(k.smd_after)
            y1=60+j*30
            svg.append(f'<text x="16" y="{y1+5}" font-size="14">{k.feature.replace("_"," ")}</text>'
                       f'<path d="M{old} {y1} H{new}" stroke="#94A3B8"/>'
                       f'<circle cx="{old}" cy="{y1}" r="7" stroke="#7B9CF5" stroke-width="2" fill="none"/>'
                       f'<circle cx="{new}" cy="{y1}" r="4" fill="#54D6C7"/>')
        svg.append('</g>')
    path=folder/'balance.svg'
    path.write_text(''.join(svg)+'</g></svg>',encoding='utf-8')
    ElementTree.parse(path)
    return path


if __name__=='__main__':
    d=Path(os.environ['LOCALAPPDATA'])/'RetailLens'/'data'/'processed'/'phase5'
    record=d/'verified.json'
    stats=json.loads(record.read_text())
    for name,digest in stats['files'].items():
        assert hashlib.sha256((d/name).read_bytes()).hexdigest()==digest
    out=draw(d)
    stats['files'][out.name]=hashlib.sha256(out.read_bytes()).hexdigest()
    record.write_text(json.dumps(stats,indent=2))
