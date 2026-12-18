"""Draw the package from the same millimetre coordinates used for the GDS."""
import csv, json, math, re, html
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle
from shapely.geometry import LineString
from review import ROOT, DESIGN, RESULTS, values

SEC=ROOT/'sections'
SEC.mkdir(exist_ok=True)
M=SEC/'layers'
M.mkdir(exist_ok=True)
S={p['name']:p for f in ('solids','accessories') for p in values(DESIGN/(f+'.csv'))}
host=values(DESIGN/'host.csv')
pins=values(DESIGN/'installed_pins.csv')
anchors=values(DESIGN/'registered.csv')
wires=values(DESIGN/'installed_copper.csv')
coil=np.loadtxt(DESIGN/'spiral_mm.csv',delimiter=',')
ink='#152f45'
navy='#203e55'
steel='#476b8b'
muted='#4e687b'
aqua='#117e77'
mint='#cce7e1'
sea='#489da4'
plum='#765383'
amber='#f5b450'
rust='#b3542c'
red='#ae433c'
ice='#e3eff4'
blue='#b7cede'
edge='#a0b6c1'
white='#ffffff'
paper='#f4f8fa'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10, 'svg.fonttype':'none','svg.hashsalt':'layout'})

def text(fig,x,y,s,size=11,color=ink,bold=False,align='left'):
    fig.text(x,y,s,ha=align,va='center',color=color,fontsize=size,weight='bold' if bold else 'normal')
def title(fig,t,sub,ref):
    text(fig,.047,.946,t,22,ink,True)
    text(fig,.955,.946,ref,13,aqua,True,'right')
    text(fig,.047,.897,sub,11.5,muted)
def save(fig,name):
    fig.savefig(SEC/(name+'.png'),dpi=190,facecolor='white')
    fig.savefig(SEC/(name+'.svg'),metadata={'Date':None})
    plt.close(fig)
def r(ax,x,y,w,h,c,ec='none',lw=.5,**kw):
    ax.add_patch(Rectangle((x,y),w,h,fc=c,ec=ec,lw=lw,**kw))
def lab(ax,x,y,t,fs=8,c=ink,**kw):
    ax.text(x,y,t,ha='center',va='center',fontsize=fs,color=c,weight='bold',**kw)
def block(ax,name,c,label='',fs=8,tc=white,**kw):
    b=S[name]
    x,y=b['x'],b['y']
    r(ax,x-b['w']/2,y-b['h']/2,b['w'],b['h'],c,white,.65,**kw)
    if label:lab(ax,x,y,label,fs,tc)
def roundel(ax,x,y,d,c,ec='none'):
    ax.add_patch(Circle((x,y),d/2,fc=c,ec=ec,lw=.5))
def base(ax):
    ax.set_xlim(-.51,5.51)
    ax.set_ylim(-.51,5.51)
    ax.set_aspect('equal')
    ax.set_xticks(range(6))
    ax.set_yticks(range(6))
    ax.tick_params(labelsize=7.7,colors=muted,length=2,pad=3)
    for p in ax.spines.values():p.set_visible(False)
    r(ax,-.4,-.4,5.8,5.8,paper,edge,.85)
def risers(ax):
    for k,p in S.items():
        if k.startswith('riser_'):roundel(ax,p['x'],p['y'],p['w'],plum)
def posts(ax):
    for k in S:
        if k.startswith('post_'):block(ax,k,red)
def tuning(ax):
    for k in ('C1','C2'):block(ax,k,plum,k,8)
def coil_path(ax,pts,color):
    # The physical track width is 140 um. Render its buffered footprint.
    poly=LineString(pts[:,:2]).buffer(.07,quad_segs=12)
    ax.fill(*poly.exterior.xy,fc=color,ec='none')
    for ring in poly.interiors:ax.fill(*ring.xy,fc=paper)
def draw(ax,i):
    base(ax)
    if i==0:
        r(ax,-.5,-.5,6,6,ice,edge)
        for name,b in S.items():
            if name.startswith('P04_reference'):block(ax,name,steel)
            if name.startswith('site_'):
                roundel(ax,b['x'],b['y'],b['w'],aqua)
                lab(ax,b['x'],b['y']-.245,name[5:],7.8)
        lab(ax,2.5,5.22,'P04   /   Pt reference',8,white)
        roundel(ax,-.12,1,.06,white)
    if i==1:
        for p in S.values():
            if p['layer']==220:
                block(ax,p['name'],navy)
                lab(ax,p['x'],p['y']-.225,p['name'],7.5)
            if p['layer']==221:
                block(ax,p['name'],amber if p['name'].endswith('a') else aqua)
            if p['layer']==222:roundel(ax,p['x'],p['y'],p['w'],edge)
    if i==2:
        for p in anchors:
            if p['kind']!='land':continue
            x,y,name=p['x'],p['y'],p['id']
            if name.startswith('L'):
                r(ax,x-p['w']/2,y-p['h']/2,p['w'],p['h'],amber if name.endswith('a') else aqua)
                continue
            color=steel if name.startswith('E') else (plum if name in ('P10','P11') else (aqua if name=='P04' else muted))
            roundel(ax,x,y,p['w'],color)
            if name.startswith('P'):
                dx,dy=0,0
                if x==.2:dx=-.318
                elif x==4.8:dx=.318
                elif y>4:dy=.285
                else:dy=-.285
                lab(ax,x+dx,y+dy,name,7.3,color)
    if i==3:
        block(ax,'POWER_SINK',steel,'Power + sinks',10.4)
        block(ax,'Yang',steel,'Yang\n2.25 × 2.25',9.5)
        block(ax,'GUARD',steel,'G',9)
        for n,b in S.items():
            if n.startswith('THIN'):block(ax,n,blue,n[4:],7.8,ink)
        for name,txt in [('CANA','ANA'),('CFLY','FLY'),('CCORE','CORE'),('CRF','RF')]:
            block(ax,name,sea)
            b=S[name]
            lab(ax,b['x'],b['y'],txt,7.7,white,rotation=90 if b['h']>b['w'] else 0)
        posts(ax)
        tuning(ax)
        risers(ax)
        ax.axhline(3.51,ls=(0,(4,4)),color=red,lw=.95)
    if i==4:
        block(ax,'laminate',mint)
        for j in range(1,17):
            n=f'RB{j:02}'
            block(ax,n,amber,n,8,ink)
        for p in pins:
            if p['ref'].startswith('RB'):
                x,y=p['x'],p['y']
                r(ax,x-p['w']/2,y-p['h']/2,p['w'],p['h'],'none',rust,.5)
        tuning(ax)
        posts(ax)
        risers(ax)
        lab(ax,3.59,2.5,'4.97 × 5.70\ninterposer',8.4,aqua)
    if i==5:
        block(ax,'laminate',mint)
        block(ax,'AFE',navy)
        for b in host:
            x=-.27+b['x_um']/1000
            y=-.30+b['y_um']/1000
            w,h=b['w']/1000,b['h']/1000
            c={201:blue,202:plum,203:sea,204:steel,205:aqua,206:amber,207:rust,208:edge,
               211:plum,212:amber,213:mint,214:mint,217:amber,218:amber}[int(b['layer'])]
            r(ax,x,y,w,h,c,navy,.35)
            if b['name']=='AFE1':lab(ax,x+w/2,y+h/2,str(int(b['ch'])),8)
            if b['layer'] in (217,218):lab(ax,x+w/2,y+h/2,'SAR + ref' if b['layer']==217 else 'Control',7.4)
        for p in pins:
            if p['ref']=='AFE':roundel(ax,p['x'],p['y'],.06,white)
        tuning(ax)
        risers(ax)
    if i==6:
        block(ax,'ferrite',steel)
        lab(ax,2.5,2.85,'Magnetic sheet',11,white)
        lab(ax,2.5,2.4,'50 µm',10,white)
        for q in values(DESIGN/'holes.csv'):
            x,y=q['X_mm'],q['Y_mm']
            roundel(ax,x,y,.16,white)
            roundel(ax,x,y,.10,amber)
            lab(ax,4.76,y,q['name'][6:],8.3,white)
    if i in (7,8):
        if i==7:
            coil_path(ax,coil[:2],plum)
            coil_path(ax,coil[-2:],plum)
            risers(ax)
            lab(ax,2.2,2.7,'Reverse leads',11,plum)
            lab(ax,4.43,1.15,'C1.1',8.5,plum)
            lab(ax,4.48,3.76,'C2.2',8.5,plum)
        else:
            coil_path(ax,coil[2:-2],rust)
            lab(ax,2.5,2.64,'8 turns',10)
            lab(ax,2.5,2.31,'Ø 5.6 mm',8.7)
        for x,y in coil[[2,-3],:2]:roundel(ax,x,y,.12,navy,white)
    if i>=3 and i!=6:
        r(ax,-.4,-.4,5.8,5.8,'none',edge,.7)
def layout():
    fig=plt.figure(figsize=(15.4,17.6),facecolor=white)
    text(fig,.046,.964,'Component placement by layer',23,ink,True)
    text(fig,.957,.965,'5.80 × 5.80 mm',14,aqua,True,'right')
    text(fig,.046,.931,'Top view throughout, including the underside. Coordinates are in mm. Z is measured from the glass-facing surface of the carrier.',11.6,muted)
    panels=[
        ('Electrodes and reference','16 recording sites and the open Pt perimeter','−530 µm'),
        ('LEDs and supports','25 emitters with anode and cathode lands','−130 to 0 µm'),
        ('Interface lands','P10 and P11 carry RF. P04 is the reference.','0 µm'),
        ('Power and control','01–14 are reservoir capacitors. G is the guard.','150 to 640 µm'),
        ('Bias resistor bank','16 × 10 GΩ underneath the interposer','235 to 530 µm'),
        ('Recording die','16 front ends, filters, shared mux and converter','590 to 640 µm'),
        ('Magnetic backing','Two Ø160 µm bores accommodate Ø100 µm feeds.','665 to 715 µm'),
        ('Coil return paths','Two leads connect to the spiral through vias.','730 to 765 µm'),
        ('Receiver spiral','35 µm copper on a 12.5 µm polyimide core','777.5 to 812.5 µm')]
    for i,(name,desc,z) in enumerate(panels):
        x=.045+(i%3)*.319
        y=.89-(i//3)*.282
        text(fig,x,y,f'{i+1:02}   {name}',12.5,ink,True)
        text(fig,x,y-.021,z,9.7,aqua,True)
        ax=fig.add_axes([x+.023,y-.241,.235,.2055])
        draw(ax,i)
        text(fig,x,y-.26,desc,9.15,muted)
    text(fig,.045,.027,'The dashed line in panel 04 marks the section at Y = 3.51 mm. Red squares mark the support posts. Purple blocks mark the tuning capacitors.',10,muted)
    save(fig,'xy_placement')

def cross_section():
    y=3.51
    fig=plt.figure(figsize=(15.6,9.8),facecolor=white)
    title(fig,'Cross section through the receiver and LED row',
          'Cut at Y = 3.51 mm, looking along +Y. Horizontal distances are in mm. Heights are in µm. The vertical scale is enlarged.', '817.5 µm electrical')
    ax=fig.add_axes([.075,.305,.592,.51])
    ax.set_xlim(-.72,5.72)
    ax.set_ylim(0,930)
    ax.set_xticks([0,1,2,3,4,5])
    ax.set_yticks([0,150,235,400,530,640,725,817.5])
    ax.set_yticklabels(['0','150','235','400','530','640','725','817.5'])
    def ticks(a):
        for p in ('top','right'):a.spines[p].set_visible(False)
        for p in ('bottom','left'):a.spines[p].set_color(edge)
        a.tick_params(colors=muted,length=3,labelsize=9)
        a.set_axisbelow(True)
        a.grid(axis='y',color=ice,lw=.8)
    ticks(ax)
    ax.set_ylabel('Z  (µm)',fontsize=10,color=muted)
    def section(a,detail):
        def fill(p,c,label='',tc=white,size=10):
            x,w=p['x'],p['w']
            low,high=1000*p['z0'],1000*p['z1']
            r(a,x-w/2,low,w,high-low,c)
            if label:lab(a,x,(low+high)/2,label,size,tc)
        for name,body in S.items():
            if abs(body['y']-y)>=body['h']/2:continue
            if name=='carrier':fill(body,navy,'21-layer carrier' if detail else '')
            elif name=='laminate':fill(body,'#9a643b','Interposer' if detail else '',size=8)
            elif name in ('bond1','bond2'):fill(body,blue)
            elif name=='ferrite':fill(body,'#5b737e','Magnetic sheet' if detail else '',size=8.7)
            elif name=='flex':fill(body,ice)
            elif name=='glass':fill(body,blue,'Glass',ink,8.5)
            elif name=='lid_allowance' and not detail:fill(body,ice,'Lid allowance',ink,8)
            elif body['layer']==220:fill(body,aqua)
            elif body['layer']==221:fill(body,rust)
            elif body['layer']==200:
                if name.startswith('RB'):color,tc,label=amber,ink,name
                elif name.startswith('THIN'):color,tc,label=blue,ink,name
                elif name=='C2':color,tc,label=plum,white,'C2'
                elif name=='AFE':color,tc,label=aqua,white,'AFE + ADC'
                else:color,tc,label=steel,white,'Power + sinks'
                fill(body,color,label if detail else '',tc,9.3)
        for pts,z0,color in [(coil[2:-2],777.5,rust),(coil[:2],730,plum),(coil[-2:],730,plum)]:
            cut=LineString(pts[:,:2]).buffer(.07,quad_segs=16).intersection(LineString([(-.5,y),(5.5,y)]))
            if not cut.is_empty:
                for segment in getattr(cut,'geoms',[cut]):
                    x,_,x1,_=segment.bounds
                    r(a,x,z0,x1-x,35,color)
        for h in values(DESIGN/'holes.csv'):
            dy=y-h['Y_mm']
            for rad,bot,top,color in [(.08,655,725,white),(.05,150,747.5,plum)]:
                if abs(dy)<rad:
                    dx=math.sqrt(rad**2-dy**2)
                    r(a,h['X_mm']-dx,bot,2*dx,top-bot,color)
    section(ax,True)
    ax.hlines(871,-.4,5.4,color=red,lw=1.05,ls=(0,(4,3)))
    ax.text(-.38,886,'871 µm limit',fontsize=9.6,weight='bold',color=red)
    ax.text(5.39,886,'53.5 µm nominal margin',ha='right',fontsize=9.6,color=aqua,weight='bold')
    ax.annotate('50 µm gap',xy=(4.625,545),xytext=(4.55,335),fontsize=8.5,rotation=90,
                color=muted,ha='center',arrowprops=dict(arrowstyle='->',color=muted,lw=.9))
    lab(ax,2.5,775,'Coil flex',9,muted)
    text(fig,.706,.815,'Electrical stack',15,ink,True)
    text(fig,.706,.773,'From the carrier upward',10,muted,True)
    text(fig,.956,.773,'µm',10,muted,True,'right')
    series=[('Carrier',150),('Fitted support gap',380),('Upper interposer',40),('Bumps and recording die',70),
            ('Clearance',15),('Bonds and magnetic sheet',70),('Flex including both Cu faces',92.5)]
    for i,(label,v) in enumerate(series):
        u=.725-i*.044
        text(fig,.706,u,label,10.5)
        text(fig,.956,u,f'{v:g}',10.5,ink,True,'right')
    text(fig,.706,.399,'Electrical total',11,aqua,True)
    text(fig,.956,.399,f'{sum(v for _,v in series):g}',11,aqua,True,'right')
    text(fig,.706,.341,'Flex layers  /  µm',10,muted,True)
    text(fig,.706,.303,'5 coat  +  35 return  +  12.5 core',10.5)
    text(fig,.706,.271,'+ 35 spiral  +  5 coat',10.5)
    small=fig.add_axes([.075,.060,.592,.148])
    small.set_xlim(ax.get_xlim())
    small.set_ylim(-580,1130)
    small.set_xticks([])
    small.set_yticks([-530,0,817.5,1097.5])
    small.set_yticklabels(['−530','0','817.5','1097.5'])
    ticks(small)
    section(small,False)
    text(fig,.075,.236,'Complete package',12,ink,True)
    text(fig,.706,.182,'6.40 × 6.40 × 1.6425 mm',13,aqua,True)
    text(fig,.706,.132,'Includes 530 µm below the carrier,',10,muted)
    text(fig,.706,.098,'280 µm above the coil and 15 µm of',10,muted)
    text(fig,.706,.064,'package allowance outside the drawing.',10,muted)
    text(fig,.075,.022,'THIN06 and THIN07 are reservoir capacitors. The post row lies outside this cut. Small joints and internal routing are omitted for clarity.',9.6,muted)
    save(fig,'cross_section')

def net_color(n):
    if n.startswith('RF_') or n=='TAP':return plum
    if n=='VLED' or n.startswith('K') or n=='LED_RET':return rust
    if n=='ECOG_REF' or n=='VCM':return '#166db1'
    if n.startswith('E'):return aqua
    if n.startswith('NC_'):return edge
    if n in ('CORE','AVDD','AGND','DGND','CIRCUIT_GND'):return navy
    return '#c48e1b'
def layer_data():
    films=values(DESIGN/'films.csv')
    for i,item in enumerate(values(DESIGN/'layers.csv')):
        n=int(item['layer'])
        if n==1:name,z='Glass vias','−530 µm'
        elif n==2:name,z='Glass traces','−130 µm'
        elif n==29:name,z='Reverse leads','730–765 µm'
        else:
            f=films[n-3]
            name=('Carrier '+str(n-2).zfill(2)) if n<24 else ('Interposer '+str(n-23).zfill(2))
            z=f"{f['z0_um']:g}–{f['z1_um']:g} µm"
        yield n,name,z,item['z_mm'],('GDS 100' if n==1 else f"GDS {n} + {int(item['via'])}")
    yield 30,'Spiral','777.5–812.5 µm',.795,'GDS 230 + 231'

def routing():
    from matplotlib.collections import PatchCollection
    from shapely.geometry import LineString
    from matplotlib.patches import Polygon
    fig=plt.figure(figsize=(17.5,22.6),facecolor=white)
    text(fig,.039,.966,'Routing by conductor level',23,ink,True)
    text(fig,.959,.966,'30 planes',14,aqua,True,'right')
    text(fig,.039,.938,'Each square spans 5.80 × 5.80 mm. Viewed from the coil side, in ascending Z. Circles include vias crossing that plane.',11.5,muted)
    key=[('Inputs',aqua),('P04 / VCM','#166db1'),('LEDs',rust),('RF',plum),('Supply / ground',navy),('Control / other','#c48e1b'),('Supports',edge)]
    for j,(label,c) in enumerate(key):
        x=.039+j*.135
        text(fig,x,.912,'■',12,c,True)
        text(fig,x+.015,.912,label,10.5,ink)
    gallery=[]
    for i,name,z,plane,gds in layer_data():
        x=.039+(i-1)%5*.188
        y=.878-((i-1)//5)*.143
        ax=fig.add_axes([x,y-.125,.143,.11073])
        ax.set_xlim(-.4,5.4)
        ax.set_ylim(-.4,5.4)
        ax.set_aspect('equal')
        ax.set_facecolor(paper)
        ax.set_xticks([])
        ax.set_yticks([])
        for edge0 in ax.spines.values():edge0.set_color(edge)
        if 24<=i<=28:r(ax,-.37,-.35,4.97,5.70,ice)
        # Generate SVG with physical, scalable widths. Trace names and owners are available on hover.
        parts=[]
        def shape(e,color,name):
            parts.append(f'<g fill="{color}"><title>{html.escape(name)}</title>{e}</g>')
        def via(x,y,d,c,label):
            roundel(ax,x,y,d,c)
            shape(f'<circle cx="{x}" cy="{y}" r="{d/2}"/>',c,label)
        if i==30:
            coil_path(ax,coil[2:-2],plum)
            pts=' '.join(f'{s:.8g},{t:.8g}' for s,t in coil[2:-2,:2])
            shape(f'<polyline points="{pts}" fill="none" stroke="{plum}" stroke-width=".14" stroke-linejoin="round" stroke-linecap="round"/>',plum,'Receiver winding')
        else:
            patches=[]
            for w in wires:
                if not min(w['z0'],w['z1'])<=plane<=max(w['z0'],w['z1']):continue
                color=net_color(w['net'])
                label=w['net']+'  /  '+w['owner']
                a,b,c,d=w['x0'],w['y0'],w['x1'],w['y1']
                width=w['width']
                if w['z0']!=w['z1']:
                    via(a,b,width,color,label)
                    continue
                strip=LineString([(a,b),(c,d)]).buffer(width/2,quad_segs=6)
                patches.append(Polygon(np.asarray(strip.exterior.coords),fc=color,ec='none'))
                shape(f'<line x1="{a}" y1="{b}" x2="{c}" y2="{d}" stroke="{color}" stroke-width="{width}" stroke-linecap="round"/>',color,label)
            ax.add_collection(PatchCollection(patches,match_original=True))
            for p in pins:
                if p['z']!=plane:continue
                a,b,w,h=p['x']-p['w']/2,p['y']-p['h']/2,p['w'],p['h']
                color=net_color(p['net'])
                r(ax,a,b,w,h,color)
                shape(f'<rect x="{a}" y="{b}" width="{w}" height="{h}"/>',color,p['net']+'  /  '+p['id'])
        if i>=29:
            for px,py in coil[[2,-3],:2]:
                via(px,py,.12,navy,'Coil via')
        text(fig,x,y,name,10.3,ink,True)
        text(fig,x+.143,y,z,8.6,muted,False,'right')
        filename=f'{i:02}_'+name.lower().replace(' ','_')+'.svg'
        svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 5.8 5.8" width="1000" height="1000"><title>{name}, {z}, {gds}</title>'
        svg+=f'<rect width="5.8" height="5.8" fill="{paper}"/><g transform="translate(.4 5.4) scale(1 -1)">'
        if 24<=i<=28:svg+=f'<rect x="-.37" y="-.35" width="4.97" height="5.7" fill="{ice}"/>'
        svg+=''.join(parts)+'</g></svg>'
        (M/filename).write_text(svg,encoding='utf8')
        gallery.append((name,z,gds,filename))
    text(fig,.039,.016,'Two glass levels, 21 carrier levels, five interposer levels and both coil faces. Individual drawings in layers/ include net and terminal labels on hover.',10,muted)
    fig.savefig(SEC/'routing.png',dpi=170,facecolor=white)
    plt.close(fig)
    return gallery

def page(gallery):
    cards=''.join(f'<a class="tile" href="layers/{path}"><strong>{name}</strong><img loading="lazy" alt="{name}" src="layers/{path}"><span>{z} · {gds}</span></a>'
                  for name,z,gds,path in gallery)
    rows=[]
    labels={'stock':'Nominal','minus':'Both −2%','plus':'Both +2%','cross1':'C1 −2%, C2 +2%',
            'cross2':'C1 +2%, C2 −2%','stress':'High loss, both +2%','loss':'High loss, both −2%'}
    for q in values(RESULTS/'trains.csv'):
        count=int(q['completed'])
        reserve=q['reserve_mW']
        rows.append(f"<tr><td>{labels[q['case']]}</td><td>{q['lag_us']:g}</td><td>{q['flash_mW']:.3f}</td>"
                    f"<td class=\"{'miss' if reserve<0 else 'ok'}\">{reserve:+.3f}</td>"
                    f"<td class=\"{'miss' if count<60 else 'ok'}\">{count}/60</td></tr>")
    html_text="""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Neural interface | Assembly viewer</title>
<style>
*{box-sizing:border-box} body{margin:auto;max-width:1160px;padding:24px 4% 60px;color:#152f45;background:#f6f9fb;font:16px/1.55 system-ui,sans-serif}
h1,h2{letter-spacing:-.02em;line-height:1.15} h1{font-size:clamp(26px,4vw,40px)} h2{margin:2em 0 .6em}
a{color:#0a6965} a:hover{color:#943e1b} nav{display:flex;gap:20px;flex-wrap:wrap;font-weight:600}
img{display:block;max-width:100%;height:auto} .view,.tile,.scroll{display:block;border:1px solid #ccdae2;background:white;border-radius:6px;overflow:hidden}
.view:hover,.tile:hover{border-color:#117e77} .grid{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(185px,1fr))}
.tile{padding:13px;text-decoration:none} .tile img{width:100%;border:1px solid #e0e8ec;margin:.65em 0} span,small{font-size:14px;color:#48667b}
.scroll{overflow-x:auto} table{width:100%;font-variant-numeric:tabular-nums;border-collapse:collapse}
td,th{text-align:right;padding:9px 12px;border-bottom:1px solid #e0e8ec;white-space:nowrap} td:first-child,th:first-child{text-align:left}
th{background:#203e55;color:white} .miss{color:#a33627;font-weight:600}.ok{color:#11746d} .muted{color:#48667b}
</style>
<header><h1>Neural interface assembly</h1>
<p>5.80 × 5.80 × 0.8175 mm electrical assembly · 6.40 × 6.40 × 1.6425 mm complete package</p>
<nav><a href="#cut">Section</a><a href="#plan">XY placement</a><a href="#planes">Conductor layers</a><a href="#test">Power test</a><a href="../design/assembly.gds">GDS</a><a href="../design/placements.csv">Placements</a></nav></header>
<h2 id="cut">Section at Y = 3.51 mm</h2>
<a class="view" href="cross_section.svg"><img src="cross_section.png" alt="Vertical assembly section with individual thicknesses and overall package"></a>
<p>Nominal height margin is 53.5 µm with selected components and fitted supports. The 380 µm support length depends on measured die, capacitor and resistor heights.</p>
<h2 id="plan">XY placement</h2>
<a class="view" href="xy_placement.svg"><img src="xy_placement.png" alt="Nine views from the recording surface to the coil"></a>
<p>Panel 06 shows the block allocation. Light blue marks front ends, teal marks filters and gold marks the shared conversion and control area. See <a href="../design/host.csv">die coordinates</a> and the <a href="../design/host.gds">die floorplan</a>.</p>
<h2 id="planes">Routing by height</h2>
<p><a href="routing.png">Open the complete routing sheet with color key</a>. Select any plane below for a scalable drawing. Hover over a trace, pad or via to identify its net. GDS numbers identify metal and via layers.</p>
<div class="grid">CARDS</div>
<h2 id="test">Power test</h2>
<p>The four-turn reader operates at 13.56 MHz, 15 mm away and aligned. The drive is 3.5 A RMS during illumination and 1.1 A RMS during idle. The 25 LEDs receive a simultaneous 2.55 mA command for 10 ms at 20 Hz. Peak demand is 251.604 mW. The 15% reserve target is 289.345 mW.</p>
<div class="scroll"><table><thead><tr><th>Capacitors</th><th>Handoff (µs)</th><th>DC (mW)</th><th>Above target (mW)</th><th>Pulses</th></tr></thead><tbody>ROWS</tbody></table></div>
<p>High loss uses 3× winding DC resistance, 0.1 Ω ESR and an additional 1 nH per arm. Nominal uses 1.5× winding DC resistance and 0.04 Ω ESR. A negative reserve can still supply the load. A 100 µs handoff reaches the 3.70 V cutoff after 11.91 µs.</p>
<p><a href="../results/rf.csv">Receiver points</a> · <a href="../results/trains.csv">Case results</a> · <a href="../results/pulse_stock_10_3.5_sites.csv">1,500 site measurements</a> · <a href="../results/gds_readback.json">Geometry check</a></p>
<p class="muted">Simulation only. Thin-film fabrication, the magnetic stack and simultaneous RF-powered recording need physical verification.</p></html>"""
    (SEC/'index.html').write_text(html_text.replace('CARDS',cards).replace('ROWS',''.join(rows)),encoding='utf8')

if __name__=='__main__':
    layout()
    cross_section()
    page(routing())
    print('Rendered component views, section and 30 conductor planes in sections/.')
