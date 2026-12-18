"""Build the assembly GDS from local tables, compare geometry, then test net connectivity."""
import csv, json
from collections import defaultdict
import klayout.db as k
from shapely import Point, Polygon, STRtree
from review import DESIGN, OUT, values, require

LEVELS = {r['z_mm']:(int(r['layer']),int(r['via'])) for r in values(DESIGN/'layers.csv')}
PINS = values(DESIGN/'installed_pins.csv')
WIRES = values(DESIGN/'installed_copper.csv')
BODIES = values(DESIGN/'solids.csv') + values(DESIGN/'accessories.csv')

def span(w):
    a,b=sorted((w['z0'],w['z1']))
    return [z for z in LEVELS if a<=z<=b]

def winding():
    with (DESIGN/'spiral_mm.csv').open() as f:
        return [tuple(map(float,p)) for p in csv.reader(f) if p and not p[0].startswith('#')]

def load(file):
    g=k.Layout()
    g.read(str(file))
    return g

def build():
    g=k.Layout()
    g.dbu=.001
    cell=g.create_cell('CARRIER')
    def layer(n):
        return cell.shapes(g.layer(int(n),0))
    def body(n,x,y,w,h,segments=0):
        box=k.DBox((x-w/2)*1000,(y-h/2)*1000,(x+w/2)*1000,(y+h/2)*1000)
        layer(n).insert(k.DPolygon.ellipse(box,segments) if segments else box)
    def track(n,points,w):
        layer(n).insert(k.DPath([k.DPoint(x*1000,y*1000) for x,y in points],1000*w,500*w,500*w,True))
    for p in PINS:
        body(LEVELS[p['z']][0],p['x'],p['y'],p['w'],p['h'])
    for w in WIRES:
        a,b=(w['x0'],w['y0']),(w['x1'],w['y1'])
        if w['z0']==w['z1']:
            track(LEVELS[w['z0']][0],[a,b],w['width'])
        else:
            require(a==b,'Nonvertical via '+w['owner'])
            for z in span(w):
                body(LEVELS[z][1],*a,w['width'],w['width'],32)
    spiral=[(x,y) for x,y,z in winding()[2:-2]]
    track(230,spiral,.14)
    for pos in (spiral[0],spiral[-1]):
        body(231,*pos,.12,.12,32)
    body(202,2.5,2.5,5.8,5.8)
    for p in BODIES:
        n=int(p['layer'])
        x,y=p['x'],p['y']
        count=96 if n==241 else (64 if n in (222,223) else 0)
        body(n,x,y,p['w'],p['h'],count)
        if n==200:
            layer(201).insert(k.DText(p['name'],x*1000,y*1000))
    for h in values(DESIGN/'holes.csv'):
        diameter=h['diameter_um']/1000
        body(242,h['X_mm'],h['Y_mm'],diameter,diameter,96)
    cut=k.Region(layer(242))
    for n in (207,208,209):
        new=k.Region(layer(n))-cut
        layer(n).clear()
        layer(n).insert(new)
    g.write(str(OUT/'assembly.gds'))

def canonical(g):
    return {str(g.get_info(i)):sorted(str(shape) for shape in g.top_cell().shapes(i).each())
            for i in g.layer_indexes()}

def readback(g):
    """Merge conductor planes geometrically. Join the planes only at scheduled vias."""
    cells=g.top_cell()
    planes={}
    def ring(it):
        return [(p.x,p.y) for p in it]
    for z,(metal,via) in LEVELS.items():
        merged=(k.Region(cells.shapes(g.layer(metal,0)))+k.Region(cells.shapes(g.layer(via,0)))).merged()
        polygons=[Polygon(ring(p.each_point_hull()),[ring(p.each_point_hole(i)) for i in range(p.holes())])
                  for p in merged.each()]
        planes[z]=STRtree(polygons)
    scale=1000/g.dbu
    def land(x,y,z):
        hits=planes[z].query(Point(round(x*scale),round(y*scale)),predicate='intersects')
        require(len(hits)==1,f'Unresolved land at {(x,y,z)}')
        return z,int(hits[0])
    parent={}
    def root(a):
        while a in parent:
            a=parent[a]
        return a
    for w in WIRES:
        if w['z0']==w['z1']:
            continue
        a=root(land(w['x0'],w['y0'],w['z0']))
        for z in span(w):
            b=root(land(w['x0'],w['y0'],z))
            if b!=a:
                parent[b]=a
    by_net,by_region=defaultdict(set),defaultdict(set)
    for p in PINS:
        r=root(land(p['x'],p['y'],p['z']))
        by_net[p['net']].add(r)
        by_region[r].add(p['net'])
    # The through-glass terminals are registered separately from package lands.
    for p in values(DESIGN/'registered.csv'):
        if p['kind']=='glass_via':
            r=root(land(p['x'],p['y'],p['z0']))
            by_net[p['net']].add(r)
            by_region[r].add(p['net'])
    opens=[n for n,s in by_net.items() if len(s)>1]
    shorts=[sorted(s) for s in by_region.values() if len(s)>1]
    # The winding is a two-terminal device. Its opposite terminals must be separate
    # AC nets up to the two spiral contacts on the reverse side.
    coil=winding()
    for p,name in [(coil[1],'RF_AC_A'),(coil[-2],'RF_AC_B')]:
        require(root(land(*p)) in by_net[name], 'Winding endpoint on wrong net: '+name)
    for i in range(1,17):
        require({p['net'] for p in PINS if p['ref']==f'RB{i:02}'}=={f'E{i:02}','VCM'},'Bias path')
    for name,a,b in [('C1','RF_AC_A','TAP'),('C2','TAP','RF_AC_B')]:
        require({p['net'] for p in PINS if p['ref']==name}=={a,b},name+' connection')
    return dict(terminals=len(PINS),pin_groups=len(by_net),isolated_supports=sum(n.startswith('NC_') for n in by_net),
                routed_levels=len(LEVELS),opens=opens,shorts=shorts)

def main():
    OUT.mkdir(exist_ok=True)
    build()
    original=load(DESIGN/'assembly.gds')
    rebuilt=load(OUT/'assembly.gds')
    a,b=canonical(original),canonical(rebuilt)
    changed=[i for i in a.keys() | b.keys() if a.get(i)!=b.get(i)]
    info=dict(gds_layers=len(a),different_layers=changed,**readback(rebuilt))
    report=json.dumps(info,indent=2)
    (OUT/'connectivity.json').write_text(report+'\n',encoding='utf8')
    print(report)
    require(not changed,'Rebuilt GDS geometry differs from design/assembly.gds')
    require(not info['opens'] and not info['shorts'],'Open or short detected')

if __name__=='__main__':
    main()
