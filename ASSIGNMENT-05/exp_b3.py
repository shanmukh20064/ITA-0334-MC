import random, json, time
from feed import *
Q,Cn,Pn=3,2,2
out={}
named={
 'I1 steady':[Seg(1.0,2,40,64,0.8-0.02*i,1.0) for i in range(5)],
 'I2 heavy spike':[Seg(c,2,40,64,0.7-0.02*i,2.0) for i,c in enumerate([1.0,1.0,2.6,1.0,1.0])],
 'I3 low battery':[Seg(1.5,2,50,48,max(0.05,0.30-0.06*i),1.0) for i in range(5)]}
rows=[]
for nm,segs in named.items():
    b=brute(segs,Q,Cn,Pn); g=greedy(segs,Q,Cn,Pn,trace=True)
    rows.append(dict(name=nm,exact=round(b[0],1),approx=round(g[0],1),match=abs(b[0]-g[0])<1e-6,exact_cfg=b[1],greedy_cfg=g[1],
        ev=b[2],exact_stats=stats(b[1],segs,Q),greedy_stats=stats(g[1],segs,Q),log=g[2]['log']))
out['named']=rows
# fairness: 60 random small instances, no filtering
rng=random.Random(2026);res=[]
for k in range(60):
    segs=rand_inst(rng,5); e,ec,_=dp(segs,Q,Cn,Pn); g,gc,info=greedy(segs,Q,Cn,Pn)
    res.append(dict(exact=e,greedy=g,cpu=segs[0].cpu))
gaps=[(r['greedy']-r['exact'])/r['exact'] for r in res]
out['random']=dict(n=60,match=sum(1 for r in res if abs(r['greedy']-r['exact'])<1e-6),mean_gap=round(sum(gaps)/60,3),median_gap=round(sorted(gaps)[30],3),max_gap=round(max(gaps),3),
   within10=sum(1 for g in gaps if g<=0.10))
# counter-example (student designed): flagship device, one very heavy burst then steady content; greedy cuts quality on the burst and then climbs back
ce=[Seg(c,2,45,64,0.8-0.02*i,1.0) for i,c in enumerate([1.0,1.0,3.0,1.0,1.0,1.0])]
b=brute(ce,Q,Cn,Pn); g=greedy(ce,Q,Cn,Pn,trace=True)
out['counter']=dict(c=[3.0 if i==2 else 1.0 for i in range(6)],exact=round(b[0],1),greedy=round(g[0],1),exact_cfg=b[1],greedy_cfg=g[1],log=g[2]['log'],
   exact_stats=stats(b[1],ce,Q),greedy_stats=stats(g[1],ce,Q),per_seg_exact=[round(x,1) for x in [seg_eval(s,c,(b[1][i-1] if i else None),Q)[0] for i,(s,c) in enumerate(zip(ce,b[1]))]],
   per_seg_greedy=[round(x,1) for x in [seg_eval(s,c,(g[1][i-1] if i else None),Q)[0] for i,(s,c) in enumerate(zip(ce,g[1]))]])
# scale
sc=[]
rng=random.Random(9)
for (Qx,Cx,Px,S) in [(3,2,2,4),(3,2,2,5),(3,2,2,6),(3,2,2,10),(3,3,3,20),(4,3,3,50),(5,3,3,100),(6,4,4,200)]:
    segs=rand_inst(rng,S,cpu=2.0)
    K=Qx*Cx*Px; row=dict(S=S,K=K,Q=Qx,brute_ev=K**S)
    if K**S<=4_000_000:
        t=time.time();b=brute(segs,Qx,Cx,Px);row['brute_ev']=b[2];row['brute_s']=round(time.time()-t,2);row['exact']=b[0]
    t=time.time();d=dp(segs,Qx,Cx,Px);row['dp_ev']=d[2];row['dp_s']=round(time.time()-t,2);row['dp_cost']=round(d[0],1)
    if 'exact' in row: assert abs(row['exact']-d[0])<1e-6
    g=greedy(segs,Qx,Cx,Px);row['greedy_ev']=S;row['greedy_cost']=round(g[0],1);row['greedy_qchg']=g[2]['qchg'];row['greedy_evict']=g[2]['evict']
    gd=dp_stats=None
    row['gap']=round((g[0]-d[0])/d[0],3)
    # quality changes / evictions of the exact plan
    pc=d[1];row['dp_qchg']=sum(1 for a,b2 in zip(pc,pc[1:]) if a[0]!=b2[0]);row['dp_evict']=row['dp_qchg']+sum(1 for a,b2 in zip(pc,pc[1:]) if b2[1]<a[1])
    sc.append(row)
out['scale']=sc
json.dump(out,open('res_b3.json','w'),indent=1,default=str)
for r in rows: print(r['name'],r['exact'],r['approx'],r['match'],r['exact_stats'],r['greedy_stats'])
print(out['random']);print({k:v for k,v in out['counter'].items() if k not in('log',)})
for l in out['counter']['log']: print(l)
for r in sc: print(r)
