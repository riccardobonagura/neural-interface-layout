"""Re-solve the tapped receiver, then excite the extracted 25-site stimulation mesh."""
import argparse, os, re, shutil, subprocess, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from review import ROOT, OUT, RESULTS, require, values, write

SIM = ROOT/'simulation'
FREQ = 13.56e6
M = 6.102585994978073e-9
RDC, FEED = .34783405488212993, .017430459961202037
CORNERS = {'stock':(1500,750), 'minus':(1470,735), 'plus':(1530,765),
           'cross1':(1470,765), 'cross2':(1530,735), 'loss':(1470,735), 'stress':(1530,765)}
VOLTAGES=(3.70,3.775,3.85)
OUTPUT = OUT/'power'

def replace_line(deck, tag, data):
    text, n = re.subn('^'+tag+' .*$',tag+' '+data,deck,flags=re.M)
    require(n==1, 'Missing or ambiguous netlist element '+tag)
    return text

def run(exe,tag,deck,output):
    # Each solve gets a fresh directory. No stale simulator files can be reused.
    (OUTPUT/(tag+'.cir')).write_text(deck,encoding='ascii')
    with tempfile.TemporaryDirectory(dir=OUTPUT) as work:
        (Path(work)/'run.cir').write_text(deck,encoding='ascii')
        p=subprocess.run([exe,'-b','-o','run.log','run.cir'],capture_output=True,cwd=work,timeout=900)
        log=(Path(work)/'run.log').read_text(errors='replace')
        (OUTPUT/(tag+'.log')).write_text(log,encoding='utf8')
        if p.returncode or re.search('error:|aborted|failed!|fatal error|timestep too small',log,re.I):
            raise RuntimeError(f'{tag} failed. See {OUTPUT}/{tag}.log\n{log[-500:]}')
        data=np.loadtxt(Path(work)/output,ndmin=2)
        require(np.isfinite(data).all(), 'Non-finite samples in '+tag)
        return data

def rf(exe,case,amps,bus):
    c1,c2=CORNERS[case]
    loss=case in ('stress','loss')
    deck=(SIM/'receiver.cir').read_text()
    peak=M*(2*np.pi*FREQ)*amps*np.sqrt(2)
    deck=replace_line(deck,'Vemf',f'src B SIN(0 {peak} {FREQ})')
    deck=replace_line(deck,'Vbus',f'dc 0 {bus}')
    deck=replace_line(deck,'Vcommon',f'cm 0 {bus/2}')
    deck=replace_line(deck,'Rseries',f'src mid {RDC*(3 if loss else 1.5)+FEED}')
    deck=replace_line(deck,'C1',f'y1 TAP {c1}p')
    deck=replace_line(deck,'C2',f'y2 B {c2}p')
    if loss:
        for tag,nodes in [('R1','A x1'),('R2','TAP x2')]:
            deck=replace_line(deck,tag,nodes+' 0.3429846676074928')
        for tag,nodes in [('L1','x1 y1'),('L2','x2 y2')]:
            deck=replace_line(deck,tag,nodes+' 7.203650000000001n')
    data=run(exe,f'rf_{case}_{amps}_{bus}',deck,'wave')
    period=1/FREQ
    grid=np.linspace(240*period,260*period,3841)
    require(data[0,0]<=grid[0] and data[-1,0]>=grid[-1],'RF transient ended early')
    current=np.trapezoid(np.interp(grid,data[:,0],data[:,1]),grid)/(20*period)
    return dict(case=case,reader_A=amps,bus=bus,C1_pF=c1,C2_pF=c2,current_A=current,dc_mW=current*bus*1000)

def sample_train(a):
    require(a.shape[1]==30 and a[-1,0]>=3.0002-1e-9,'Incomplete train')
    t,monitor=a[:,0],a[:,2]
    current=a[:,3:28]*1e3
    events,sites,trip=[],[],None
    for i in range(60):
        start=.0002+.05*i
        on=(t>=start-1e-12)&(t<=start+.01+1e-12)
        flat=(t>=start+.000002)&(t<=start+.009999)
        full=(t>=start-1e-12)&(t<=start+.05+1e-12)
        off=(t>=start+.010003)&(t<=start+.04999)
        bad=np.flatnonzero(on & (monitor<3.7))
        if len(bad):
            k=bad[0]
            trip=(t[k-1]+(3.7-monitor[k-1])*(t[k]-t[k-1])/(monitor[k]-monitor[k-1])-start)*1e6
        charge=np.trapezoid(current[full],t[full],axis=0)*1000
        low,high=current[flat].min(axis=0),current[flat].max(axis=0)
        gate=np.trapezoid(a[full,28],t[full])*1e6
        delay=(t[np.flatnonzero(full & (a[:,29]>.499))[0]]-start)*1e6
        leakage=abs(current[off]).max()
        good=not len(bad) and min(low)>=2.5 and max(high)<=2.551 and abs(gate-1e4)<.1 and leakage<1e-6
        events.append(dict(pulse=i+1,start_s=start,min_monitor_V=min(monitor[on]),min_plateau_mA=min(low),
                           max_plateau_mA=max(high),pre_next_V=np.interp(start+.05-2e-6,t,monitor),
                           gate_area_us=gate,observed_handoff_us=delay,max_off_mA=leakage,credited=int(good)))
        if not good:
            break
        for j in range(25):
            sites.append(dict(pulse=i+1,led=j+1,minimum_mA=low[j],maximum_mA=high[j],charge_uC=charge[j]))
    return events,sites,trip

def train(exe,points,case,lag):
    tag=f'{case}_{lag}us'
    deck=(SIM/f'train_{lag}us.cir').read_text()
    base=float(re.search(r'^Ibase bus 0 (.*)',deck,re.M)[1])
    for mode,amps in [('full',3.5),('idle',1.1)]:
        currents=[points[case,amps,v] for v in VOLTAGES]
        xy=[0,currents[0],*sum(([v,i] for v,i in zip(VOLTAGES,currents)),[]),5,currents[-1]]
        deck=replace_line(deck,'B'+mode,mode+' 0 V=pwl(v(bus),'+','.join(f'{x:.12g}' for x in xy)+')')
    data=run(exe,tag,deck,'wave.dat')
    events,sites,trip=sample_train(data)
    write(OUTPUT/(tag+'_events.csv'),events)
    if sites:
        write(OUTPUT/(tag+'_sites.csv'),sites)
    if case=='stock' and lag==10:
        np.savez_compressed(OUTPUT/'train.npz',samples=data)
    available=points[case,3.5,3.85]*3850
    peak=(base+25*.00255)*3850
    result=dict(case=case,lag_us=lag,flash_mW=available,peak_mW=peak,reserve_mW=available-1.15*peak,
                completed=sum(q['credited'] for q in events),cutoff_us=trip,
                min_monitor_V=min(q['min_monitor_V'] for q in events),min_plateau_mA=min(q['min_plateau_mA'] for q in events),
                min_charge_uC=min((q['charge_uC'] for q in sites),default=None))
    print(f"{tag}: {available:.4f} mW available, {result['reserve_mW']:+.4f} mW beyond reserve, {result['completed']}/60, "
          f"{result['min_monitor_V']:.6f} V minimum"+(f", cutoff {trip:.4f} us" if trip is not None else ''),flush=True)
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--all',action='store_true',help='Include capacitor, loss and late-handoff tests')
    parser.add_argument('--ngspice',help='Path to ngspice or ngspice_con.exe')
    parser.add_argument('--jobs',type=int,default=2,help='Concurrent simulations')
    args=parser.parse_args()
    exe=args.ngspice or os.getenv('NGSPICE') or shutil.which('ngspice_con') or shutil.which('ngspice')
    if not exe:
        parser.error('Install ngspice and put it on PATH or provide --ngspice PATH')
    exe=str(Path(shutil.which(exe) or exe).resolve())
    OUTPUT.mkdir(parents=True,exist_ok=True)
    cases=list(CORNERS) if args.all else ['stock']
    jobs=[(k,i,v) for k in cases for i in (1.1,3.5) for v in VOLTAGES]
    trains=[(k,10) for k in cases]+([('stock',100)] if args.all else [])
    print(f'Running {len(jobs)} receiver and {len(trains)} LED simulations...',flush=True)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        curves=list(pool.map(lambda job:rf(exe,*job),jobs))
        write(OUTPUT/'rf.csv',curves)
        points={(a['case'],a['reader_A'],a['bus']):a['current_A'] for a in curves}
        rows=list(pool.map(lambda job:train(exe,points,*job),trains))
    write(OUTPUT/'trains.csv',rows)
    # Compare saved measurements only after independent simulation.
    model={(a['case'],a['reader_A'],a['bus']):a['dc_mW'] for a in values(RESULTS/'rf.csv')}
    max_error=max(abs(1000*k[2]*i-model[k]) for k,i in points.items())
    print(f'Largest RF deviation {max_error:.6g} mW')
    require(max_error<.05,'RF deviation exceeds 0.05 mW')
    table={(a['case'],a['lag_us']):a for a in values(RESULTS/'trains.csv')}
    for row in rows:
        want=table[row['case'],row['lag_us']]
        require(row['completed']==want['completed'],'Pulse count mismatch')
        for k,tol in [('min_monitor_V',.001),('min_plateau_mA',.002),('min_charge_uC',.02),('cutoff_us',.1)]:
            if want[k]!='':
                require(row[k] is not None and abs(row[k]-want[k])<tol,'Mismatch in '+k)
    print('Power replay agrees with the saved measurements. See out/power/.')

if __name__=='__main__':
    main()
