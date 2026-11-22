import bgsched, random, copy, json, statistics as st
from bgsched import *
out={}
def mk(i,t,kind,size,sens=True,enc=False): return Item(i,t,kind,size,sens,enc)
# ---------- A1.5 trace scenario (also reused as test T0)
def trace_scenario():
    T=34
    net=[2]*T
    for t in range(6,10): net[t]=0                     # connectivity loss
    doze=[t>=12 for t in range(T)]                    # Doze entry at t=12
    env=Env(T,net,doze,[False]*T,b0=60,logout=26)     # user logout at t=26
    items=[mk(1,0,'normal',2.0),mk(2,4,'bulk',8.0),mk(3,14,'critical',0.2),mk(4,15,'normal',1.0),mk(5,19,'high',0.8),mk(6,24,'normal',2.0)]
    return items,env
items,env=trace_scenario()
s=Sim(copy.deepcopy(items),env,'prio',log=True); r=s.run()
out['trace']={'log':s.log,'summary':r}
# ---------- B1.1 three validation scenarios (both strategies)
def sc_good():
    rng=random.Random(11);T=120
    it=gen_items(rng,30,T); return it,flat_env(T,2,False,False,90)
def sc_doze_low():
    rng=random.Random(12);T=120
    it=gen_items(rng,30,T,spread=lambda r,i:r.randrange(0,60))
    doze=[t>=30 for t in range(T)]; net=[2 if (t//7)%3!=2 else 0 for t in range(T)]
    return it,Env(T,net,doze,[False]*T,b0=22)
def sc_revoke():
    T=60
    its=[mk(1,0,'normal',3.0),mk(2,1,'bulk',8.0),mk(3,2,'high',1.0),mk(4,3,'normal',2.0),mk(5,10,'critical',0.2)]
    its[4].needs_perm=False                         # critical alert path does not need BODY_SENSORS
    env=Env(T,[2]*T,[False]*T,[False]*T,b0=80,perm_revoke=3)   # revoked while #2 (8MB) is uploading
    return its,env
sc={}
for name,f in (('good',sc_good),('doze_low',sc_doze_low),('revoke',sc_revoke)):
    it,env=f(); sc[name]={}
    for s in ('fifo','prio'):
        ss=Sim(copy.deepcopy(it),env,s,log=(name=='revoke')); sc[name][s]=ss.run()
        if name=='revoke' and s=='prio': sc[name]['log']=ss.log
out['scenarios']=sc
# ---------- B1.4 ensemble (same workloads for both strategies)
R={'fifo':[],'prio':[]}
for seed in range(30):
    rng=random.Random(100+seed);T=240
    it=gen_items(rng,120,T); env=flappy_env(rng,T,doze_from=90,b0=45)
    for s in R: R[s].append(Sim(copy.deepcopy(it),env,s).run())
keys=['enqueued','deferred_items','defer_ticks','cancelled','ok','peak','residual','wasted_mb','failed_attempts','crit_delivered','crit_total','crit_lat_mean','crit_lat_max','battery_used','evals','mb_up','leak']
out['ensemble']={s:{k:[round(st.mean([r[k] for r in R[s] if r[k] is not None]),2),round(st.pstdev([r[k] for r in R[s] if r[k] is not None]),2)] for k in keys} for s in R}
wins=sum(1 for a,b in zip(R['fifo'],R['prio']) if b['wasted_mb']<=a['wasted_mb']); out['ensemble']['waste_wins']=wins
out['ensemble']['ok_wins']=sum(1 for a,b in zip(R['fifo'],R['prio']) if b['ok']>a['ok'])
out['ensemble']['ok_loss']=sum(1 for a,b in zip(R['fifo'],R['prio']) if b['ok']<a['ok'])
out['ensemble']['critlat_worse']=sum(1 for a,b in zip(R['fifo'],R['prio']) if (b['crit_lat_mean'] or 0)>(a['crit_lat_mean'] or 0))
json.dump(out,open('res_b1.json','w'),indent=1)
for l in out['trace']['log']: print(l)
print(out['trace']['summary'])
for n in sc: print(n,sc[n]['fifo']['ok'],sc[n]['prio']['ok'],sc[n]['fifo']['cancelled'],sc[n]['prio']['cancelled'],sc[n]['prio']['after_revoke'])
print(out['ensemble']['waste_wins'],out['ensemble']['ok_wins'],out['ensemble']['ok_loss'],out['ensemble']['critlat_worse'])
