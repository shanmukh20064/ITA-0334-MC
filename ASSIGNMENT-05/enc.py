"""Task B4: heuristic vs exhaustive choice of resolution / bitrate / upload timing."""
import random, math, json, itertools
CLIP=15.0
RES={'360p':0.23,'480p':0.41,'720p':0.92,'1080p':2.07}
BR=[0.5,1,2,4,6,8]
RANGE={'360p':(0.5,2),'480p':(1,4),'720p':(2,6),'1080p':(4,8)}
TIMING=['now','wait-wifi','wait-charge']
LINK={'wifi':(0.8,),'lte':(1.6,),'poor':(2.2,)}
def dev(name,cpu,hw,batt,mah,link,bw,charging,deadline,wifi_bw=40.0):
    return dict(name=name,cpu=cpu,hw=hw,batt=batt,mah=mah,link=link,bw=bw,charging=charging,deadline=deadline,wifi_bw=wifi_bw)
def metrics(d,res,br,tim,use_hw=True):
    mp=RES[res]; hw=d['hw'] and use_hw
    enc_t=CLIP*mp*3.0/(d['cpu']*(4.0 if hw else 1.0))
    enc_w=0.9 if hw else 2.2
    link=d['link']; bw=d['bw']; radio=LINK[link][0]
    delay=0.0; charging=d['charging']
    if tim=='wait-wifi' and link!='wifi': link='wifi'; bw=d['wifi_bw']; radio=0.8; delay=20.0
    if tim=='wait-charge' and not charging: charging=True; delay=90.0
    mb=br*CLIP/8.0; up_t=mb*8.0/bw
    e_enc=enc_t*enc_w; e_up=up_t*radio
    bj=d['mah']*3.7*3.6
    batt_use=0.0 if charging else (e_enc+e_up)/bj*100.0
    if tim=='wait-charge' and d['charging']==False: batt_use=e_enc/bj*100.0   # encoded now on battery, upload while charging
    qual=(mp**0.5/1.44)*(1-math.exp(-br/(1.2*mp**0.6)))
    return dict(enc_t=enc_t,up_t=up_t,mb=mb,e_j=e_enc+e_up,batt_use=batt_use,qual=qual,delay=delay,rem=d['batt']-batt_use)
def feasible(d,res,br,tim,m):
    lo,hi=RANGE[res]
    if not (lo<=br<=hi): return False
    if m['enc_t']>60.0 or m['up_t']>300.0: return False
    if m['delay']>d['deadline']: return False
    if m['rem']<10.0: return False
    return True
def cost(d,m):
    wE=1.0+3.0*(1-d['batt']/100.0)**2
    return wE*m["batt_use"]*400.0+40.0*(1-m['qual'])+0.05*m['delay']
def exhaustive(d):
    best=None;ev=0;nf=0
    for res in RES:
        for br in BR:
            for tim in TIMING:
                ev+=1; m=metrics(d,res,br,tim)
                if not feasible(d,res,br,tim,m): continue
                nf+=1; c=cost(d,m)
                if best is None or c<best[0]: best=(c,res,br,tim,m)
    return best,ev,nf
def heuristic(d):
    ev=0
    # rule 1: upload timing
    tim='now'; mb_hint=2*CLIP/8
    if not d['charging'] and d['link']!='wifi' and (d['batt']<30 or d['link']=='poor') and d['deadline']>=20: tim='wait-wifi'
    elif d['batt']<15 and not d['charging'] and d['deadline']>=90: tim='wait-charge'
    budget=0.10 if d["batt"]>=50 else 0.04
    best=None
    # rule 2/3: highest resolution whose (cpu-only) encode estimate fits 1.5x clip; then highest bitrate within upload and battery budget
    for res in ['1080p','720p','480p','360p']:
        ev+=1
        est=CLIP*RES[res]*3.0/d['cpu']          # heuristic ignores the hardware encoder flag
        if est>1.5*CLIP: continue
        for br in sorted(BR,reverse=True):
            ev+=1
            m=metrics(d,res,br,tim)
            if feasible(d,res,br,tim,m) and m['up_t']<=90.0 and m['batt_use']<=budget:
                return (cost(d,m),res,br,tim,m),ev
    m=metrics(d,'360p',0.5,tim); return (cost(d,m),'360p',0.5,tim,m),ev+1
def rand_dev(rng,i):
    link=rng.choices(['wifi','lte','poor'],[0.35,0.45,0.2])[0]
    bw={'wifi':rng.uniform(20,60),'lte':rng.uniform(3,15),'poor':rng.uniform(0.4,2)}[link]
    return dev(f'rnd{i}',round(rng.choice([0.5,0.8,1.0,1.5,2.0,3.0]),1),rng.random()<0.6,round(rng.uniform(8,100)),rng.choice([3000,4000,5000]),link,round(bw,1),rng.random()<0.15,rng.choice([30,120]))
SAMPLE=[dev('D1 flagship, Wi-Fi',3.0,True,85,5000,'wifi',45,False,30),
 dev('D2 flagship, LTE',3.0,True,60,5000,'lte',10,False,30),
 dev('D3 mid-range, LTE',1.5,True,45,4000,'lte',8,False,30),
 dev('D4 mid-range, poor link',1.5,True,70,4000,'poor',1.2,False,120),
 dev('D5 low-end, LTE, low battery',0.5,False,22,3000,'lte',6,False,120),
 dev('D6 low-end, Wi-Fi',0.5,False,80,3000,'wifi',30,False,30),
 dev('D7 flagship, charging',3.0,True,40,5000,'lte',12,True,30),
 dev('D8 low-end CPU + HW encoder',0.5,True,65,4000,'wifi',35,False,30)]
if __name__=='__main__':
    out={'sample':[],}
    for d in SAMPLE:
        h,hev=heuristic(d); x,xev,nf=exhaustive(d)
        out['sample'].append(dict(dev=d,heur=dict(res=h[1],br=h[2],tim=h[3],**{k:round(v,3) for k,v in h[4].items()},cost=round(h[0],2)),
            opt=dict(res=x[1],br=x[2],tim=x[3],**{k:round(v,3) for k,v in x[4].items()},cost=round(x[0],2)),hev=hev,xev=xev,nf=nf))
    rng=random.Random(77); agaps=[];viol=0;nox=0;gaps=[];worst=None;n=5000;opt=0;infeas=0;hev_t=0;xev_t=0
    for i in range(n):
        d=rand_dev(rng,i); h,hev=heuristic(d); x,xev,nf=exhaustive(d); hev_t+=hev;xev_t+=xev
        if x is None: infeas+=1; nox+=1; continue
        m=h[4]; hf=feasible(d,h[1],h[2],h[3],m)
        if not hf: infeas+=1; viol+=1; continue
        agaps.append(h[0]-x[0])
        g=(h[0]-x[0])/abs(x[0]) if x[0]!=0 else 0; gaps.append(g)
        if h[1:4]==x[1:4]: opt+=1
        if worst is None or g>worst[0]: worst=(g,d,h,x)
    gs=sorted(gaps)
    out['random']=dict(n=n,usable=len(gaps),infeasible_or_violating=infeas,same_choice=opt,mean_gap=round(sum(gaps)/len(gaps),3),median=round(gs[len(gs)//2],3),p90=round(gs[int(len(gs)*0.9)],3),max=round(gs[-1],3),
        viol=viol,no_feasible=nox,abs_mean=round(sum(agaps)/len(agaps),2),abs_median=round(sorted(agaps)[len(agaps)//2],2),abs_p90=round(sorted(agaps)[int(len(agaps)*.9)],2),abs_max=round(max(agaps),2),within5=sum(1 for g in gaps if g<=0.05),hev_mean=round(hev_t/n,1),xev=round(xev_t/n,1))
    g,d,h,x=worst
    out['worst']=dict(gap=round(g,3),dev=d,heur=dict(res=h[1],br=h[2],tim=h[3],**{k:round(v,3) for k,v in h[4].items()}),opt=dict(res=x[1],br=x[2],tim=x[3],**{k:round(v,3) for k,v in x[4].items()}))
    out['gaps']=[round(x,4) for x in gaps];out['absgaps']=[round(x,3) for x in agaps]
    # production-scale space (illustrative count)
    out['space']=dict(toy=len(RES)*len(BR)*len(TIMING),prod=4*6*3*3*4*3*5)  # res*br*timing*codec*preset*GOP*cap
    json.dump(out,open('res_b4.json','w'),indent=1)
    for s in out['sample']: print(s['dev']['name'],'| H',s['heur']['res'],s['heur']['br'],s['heur']['tim'],round(s['heur']['batt_use'],2),round(s['heur']['cost'],1),'| X',s['opt']['res'],s['opt']['br'],s['opt']['tim'],round(s['opt']['batt_use'],2),round(s['opt']['cost'],1))
    print(out['random']);print(out['worst']);print(out['space'])
