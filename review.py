"""Offline integrity, geometry and power checks. No Python packages are required."""
from pathlib import Path
import csv, hashlib, itertools, json, math

ROOT = Path(__file__).resolve().parent
DESIGN, RESULTS, OUT = (ROOT/p for p in ('design', 'results', 'out'))

def read(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def values(path):
    def parse(s):
        try:
            return float(s)
        except (TypeError, ValueError):
            return s
    return [{k:parse(v) for k,v in row.items()} for row in read(path)]

def write(path, data):
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)

def require(condition, message):
    if not condition:
        raise ValueError(message)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def check():
    manifest = json.loads((ROOT/'sha256.json').read_text(encoding='utf8'))
    for name,sha in manifest.items():
        require(digest(ROOT/name)==sha, f'File differs from supplied version: {name}')
    print(f'{len(manifest)} files verified by SHA-256')
    bodies = values(DESIGN/'solids.csv') + values(DESIGN/'accessories.csv')
    st = {p['name']:p for p in bodies}
    envelope = json.loads((DESIGN/'envelope.json').read_text())
    parts = values(DESIGN/'placements.csv')
    require(len(parts)==40 and len({p['ref'] for p in parts})==40, 'Component count')
    for p in parts:
        b=st[p['ref']]
        require(abs(b['z1']-b['z0']-p['height']) < 1e-8, 'Height of '+p['ref'])
        for i,j in [('x','w'),('y','h')]:
            require(abs(b[i]-p[i]-p[j]/2)<1e-8, 'Position of '+p['ref'])
    height = st['flex']['z1'] - st['carrier']['z0']
    require(abs(height-envelope['xyz'][2]) < 1e-9 and height<=.871, 'Assembly height')
    package=st['lid_allowance']['z1']-st['glass']['z0']+.015
    require(abs(package-envelope['complete'][2])<1e-9 and package<=1.696, 'Package height')
    active=[s for s in bodies if s['z0']>=0 and s['name']!='lid_allowance']
    for p in active:
        for pos,w in [('x','w'),('y','h')]:
            require(abs(p[pos]-2.5)+p[w]/2<=2.900001, 'XY edge of '+p['name'])
    holes={h['name']:h for h in values(DESIGN/'holes.csv')}
    for a,b in itertools.combinations(active,2):
        if min(a['z1'],b['z1']) <= max(a['z0'],b['z0'])+1e-9:
            continue
        if b['name'] in holes and a['layer'] in (207,208,209,210):
            h=holes[b['name']]
            require(h['X_mm']==b['x'] and h['Y_mm']==b['y'] and h['radial_um']>=30, 'RF feed bore')
            continue
        require(any(abs(a[k]-b[k])+1e-9>=(a[w]+b[w])/2 for k,w in [('x','w'),('y','h')]),
                f"Collision between {a['name']} and {b['name']}")
    print(f"Assembly 5.80 x 5.80 x {height:.4f} mm | package 6.40 x 6.40 x {package:.4f} mm")
    print(f"Height allowance {(.871-height)*1000:.1f} um | {len(parts)} component placements")
    nets=read(DESIGN/'installed_nets.csv')
    pins=read(DESIGN/'installed_pins.csv')
    require(len(nets)==64 and len(pins)==239,'Net or terminal count')
    vias=[q for q in read(DESIGN/'registered.csv') if q['kind']=='glass_via']
    require(len(vias)==17, 'Glass terminal count')
    for n in nets:
        actual={p['id'] for p in pins+vias if p['net']==n['net']}
        require(n['connected']=='True' and actual==set(n['terminals'].split()),n['net'])
    print('64 routed net terminal lists match. Run geometry.py for polygon connectivity.')
    events = values(RESULTS/'pulse_stock_10_3.5.csv')
    sites = values(RESULTS/'pulse_stock_10_3.5_sites.csv')
    require(len(sites)==1500 and {(e['pulse'],e['led']) for e in sites}==
            set(itertools.product(range(1,61),range(1,26))), 'Pulse coverage')
    require(len(events)==60 and all(e['credited']==1 and e['min_monitor_V']>=3.70 for e in events),'Pulse acceptance')
    require(all(e['minimum_mA']>=2.5 and e['maximum_mA']<=2.551 for e in sites),'LED current')
    rf=values(RESULTS/'rf.csv')
    trains=values(RESULTS/'trains.csv')
    require(len(rf)==42 and len(trains)==8,'Power matrix')
    for t in trains:
        r=next(a for a in rf if a['case']==t['case'] and a['bus']==3.85 and a['reader_A']==3.5)
        peak=t['standby_mW']+3.85*25*2.55
        require(abs(t['flash_mW']-r['dc_mW'])<1e-6 and abs(t['peak_mW']-peak)<1e-6 and
                abs(r['current_A']*3850-1.15*peak-t['reserve_mW'])<1e-6, 'Power balance')
        require(t['completed']==(60 if t['lag_us']==10 else 0), 'Unexpected handoff result')
    t=next(t for t in trains if t['case']=='stock' and t['lag_us']==10)
    print(f"Available {t['flash_mW']:.3f} mW | demand {t['peak_mW']:.3f} mW | above 15% reserve {t['reserve_mW']:.3f} mW")
    print(f"60/60 pulses, 1500 site measurements | minimum {min(x['minimum_mA'] for x in sites):.6f} mA, {min(e['min_monitor_V'] for e in events):.6f} V")
    print(f"100 us delay: cutoff at {trains[-1]['cutoff_us']:.3f} us (expected failure).")
    print('Saved electrical results checked. Use simulate.py for fresh ngspice waveforms.')

if __name__=='__main__':
    check()
