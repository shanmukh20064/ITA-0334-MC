"""Tasks A5/B3: scrolling-feed renderer model, exact (exhaustive / DP) vs adaptive greedy."""
import itertools, random, math, json
F=60                      # frames per segment (1 s at 60 fps)
W_DROP=2.0; W_Q=10.0     # cost per dropped frame; per quality step below max, per segment
KQ=[3.0,6.0,10.0,15.0,21.0,28.0,36.0,45.0]      # decode ms per unit complexity, by quality level (index)
def mk_levels(Q,Cn,Pn):
    qs=list(range(Q)); caches=[16,32,48,64][:Cn] if Cn<=4 else [16*(i+1) for i in range(Cn)]
    pfs=[1,2,4,6][:Pn] if Pn<=4 else list(range(1,Pn+1))
    return qs,caches,pfs
class Seg:
    def __init__(s,c,v,ws,mem,batt,cpu=1.0): s.c,s.v,s.ws,s.mem,s.batt,s.cpu=c,v,ws,mem,batt,cpu
def kq(q,Q):  # scale quality index to the KQ table (top level = KQ[Q-1])
    return KQ[q] if Q<=len(KQ) else KQ[-1]*q/(Q-1)
def seg_eval(seg,cfg,prev,Q):
    q,cache,pf=cfg
    hit=min(0.95,cache/seg.ws)
    if prev is not None and prev[0]!=q: hit*=0.3             # decoded bitmaps of other quality are invalid
    hidden=min(0.85,0.12*pf*2.0/seg.v)
    dec=kq(q,Q)*seg.c*seg.cpu*(1-hit)*(1-hidden)
    frame=6.0+dec
    d=min(1.0,max(0.0,(frame-16.0)/16.0)); drops=F*d
    energy=F*(0.02*kq(q,Q)*seg.c*seg.cpu*(1-hit)+0.025*pf*seg.v+0.004*cache)
    if cache>seg.mem: energy+=25.0                           # memory-pressure (GC / lmk) penalty
    if prev is not None: energy+=0.1*abs(cache-prev[1])
    wE=1.0+2.0*(1.0-seg.batt)
    cost=W_DROP*drops+wE*energy+W_Q*(Q-1-q)
    return cost,frame,drops,energy
def seq_cost(segs,cfgs,Q):
    tot=0;prev=None;ms=[]
    for s,c in zip(segs,cfgs):
        co,fr,dr,en=seg_eval(s,c,prev,Q); tot+=co; ms.append((fr,dr,en)); prev=c
    return tot,ms
def all_cfgs(Q,Cn,Pn):
    qs,cs,ps=mk_levels(Q,Cn,Pn); return list(itertools.product(qs,cs,ps))
def brute(segs,Q,Cn,Pn):
    K=all_cfgs(Q,Cn,Pn); n=len(segs); best=(1e18,None); ev=0
    # precompute per-segment cost for each (prev cfg index or None, cfg index)
    first=[seg_eval(segs[0],c,None,Q)[0] for c in K]
    tab=[[[seg_eval(segs[s],K[b],K[a],Q)[0] for b in range(len(K))] for a in range(len(K))] for s in range(1,n)]
    for seq in itertools.product(range(len(K)),repeat=n):
        ev+=1; t=first[seq[0]]
        for s in range(1,n): t+=tab[s-1][seq[s-1]][seq[s]]
        if t<best[0]: best=(t,seq)
    return best[0],[K[i] for i in best[1]],ev
def dp(segs,Q,Cn,Pn):
    K=all_cfgs(Q,Cn,Pn); n=len(segs); ev=0
    cur=[seg_eval(segs[0],c,None,Q)[0] for c in K]; ev+=len(K); back=[]
    for s in range(1,n):
        nxt=[];bp=[]
        for b in range(len(K)):
            best=1e18;arg=0
            for a in range(len(K)):
                v=cur[a]+seg_eval(segs[s],K[b],K[a],Q)[0]; ev+=1
                if v<best: best=v;arg=a
            nxt.append(best);bp.append(arg)
        cur=nxt;back.append(bp)
    b=min(range(len(K)),key=lambda i:cur[i]);tot=cur[b];path=[b]
    for bp in reversed(back): b=bp[b]; path.append(b)
    path.reverse(); return tot,[K[i] for i in path],ev
def greedy(segs,Q,Cn,Pn,start=None,trace=False):
    qs,cs,ps=mk_levels(Q,Cn,Pn)
    q=max(0,Q-int(round(segs[0].cpu))) if start is None else start[0];  ci=min(1,len(cs)-1) if start is None else cs.index(start[1]); pi=0 if start is None else ps.index(start[2])
    cool=0;cfgs=[];prev=None;tot=0;qchg=0;evict=0;log=[];steady=0;measure=None
    for i,s in enumerate(segs):
        if measure is not None:
            fr,batt=measure; old=(q,ci,pi)
            if fr>16.0:                                     # jank: first lower quality, then more prefetch, then bigger cache
                if q>0: q=max(0,q-(2 if fr>32.0 else 1))   # severe jank (>2 frames): drop two quality levels
                elif pi<len(ps)-1: pi+=1
                elif ci<len(cs)-1: ci+=1
            elif fr<10.0:                                   # headroom: raise quality unless battery is low
                if batt<0.25:
                    if pi>0: pi-=1
                    elif ci>0: ci-=1
                elif q<Q-1 and cool<=0: q+=1
                elif q==Q-1 and pi>0 and fr<8.0: pi-=1                            # already at best quality with headroom: trim energy
            else:
                if batt<0.25 and pi>0: pi-=1
            cool-=1
            if fr>16.0 and q<old[0]: cool=2
            steady=steady+1 if (q,ci,pi)==old else 0
            if q!=old[0]: qchg+=1; evict+=1                 # whole bitmap cache flushed
            if ci<old[1]: evict+=1
            if trace: log.append((i,round(measure[0],1),round(measure[1],2),old,(q,ci,pi)))
        cfg=(q,cs[ci],ps[pi]); co,fr,dr,en=seg_eval(s,cfg,prev,Q); tot+=co
        cfgs.append(cfg); prev=cfg; measure=(fr,s.batt)
    return tot,cfgs,dict(qchg=qchg,evict=evict,steady=steady,log=log,evals=len(segs))
def rand_inst(rng,n,cpu=None):
    segs=[]; cpu=cpu or rng.choice([1.0,2.0,3.0])
    b=rng.uniform(0.3,0.9)
    for i in range(n):
        segs.append(Seg(round(rng.uniform(0.6,2.4),2),round(rng.choice([1,1.5,2,3,4]),1),round(rng.uniform(20,80),0),rng.choice([32,48,64]),round(max(0.05,b-0.04*i),2),cpu))
    return segs
def stats(cfgs,segs,Q):
    t,ms=seq_cost(segs,cfgs,Q)
    return dict(cost=round(t,1),drops=round(sum(m[1] for m in ms),1),energy=round(sum(m[2] for m in ms),1),meanq=round(sum(c[0] for c in cfgs)/len(cfgs),2))
