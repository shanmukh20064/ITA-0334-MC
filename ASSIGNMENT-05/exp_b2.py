import bgsched, random, copy, json
from bgsched import *
N=200;T=480
def env_for(seed=7):
    rng=random.Random(seed); return flappy_env(rng,T,p_up=0.55,mean_spell=6,doze_from=240,b0=60)
def mkwl(seed,n,arr,size_scale,sens_enc):
    rng=random.Random(seed); its=[]
    kinds=['critical','high','normal','bulk']
    for i in range(n):
        k=rng.choices(kinds,(0.1,0.25,0.4,0.25) if size_scale=='big' else (0.1,0.3,0.55,0.05))[0]
        sz={'big':{'critical':(0.1,0.3),'high':(1.5,4.0),'normal':(2.5,6.0),'bulk':(4.0,8.0)},
            'small':{'critical':(0.1,0.3),'high':(0.2,0.8),'normal':(0.3,1.5),'bulk':(1.0,2.0)}}[size_scale][k]
        t=rng.randrange(*arr)
        sens=rng.random()<0.5
        its.append(Item(i,t,k,round(rng.uniform(*sz),2),sens,encrypted=(not sens) or sens_enc))
    return its
WL={'A':mkwl(21,N,(0,200),'small',True),'B':mkwl(22,N,(230,330),'big',False),
    'C1 (B timing, A sizes)':mkwl(23,N,(230,330),'small',False),
    'C2 (A timing, B sizes)':mkwl(24,N,(0,200),'big',True)}
env=env_for()
out={}
for name,it in WL.items():
    out[name]={}
    for s in ('fifo','prio'):
        r=Sim(copy.deepcopy(it),env,s).run(); r['mean_size']=round(sum(i.size for i in it)/len(it),2); r['n']=len(it); out[name][s]=r
# size sweep: same constraints, N varies
sweep={}
for n in (50,100,200,400,800):
    sweep[n]={}
    for nm,(arr,sc,se) in {'A':((0,200),'small',True),'B':((230,330),'big',False)}.items():
        it=mkwl(30+n,n,arr,sc,se); sweep[n][nm]={s:Sim(copy.deepcopy(it),env,s).run() for s in('fifo','prio')}
out['sweep']=sweep
# structural property: usable airtime
good=sum(1 for t in range(T) if env.net[t]==2 and (not env.doze[t] or in_window(t)))
out['usable_ticks']=good
out['usable_in_arrival_B']=sum(1 for t in range(230,T) if env.net[t]==2 and (not env.doze[t] or in_window(t)))
out['good_before_doze']=sum(1 for t in range(0,240) if env.net[t]==2)
json.dump(out,open('res_b2.json','w'),indent=1)
for k in ('A','B','C1 (B timing, A sizes)','C2 (A timing, B sizes)'):
    for s in('fifo','prio'):
        r=out[k][s]; print(k,s,{x:r[x] for x in('ok','deferred_items','defer_ticks','cancelled','failed_attempts','wasted_mb','residual','crit_delivered','crit_total','mean_size')})
print(good,out['usable_in_arrival_B'],out['good_before_doze'])
for n in sweep: print(n,{nm:(sweep[n][nm]['prio']['ok'],sweep[n][nm]['prio']['defer_ticks'],sweep[n][nm]['prio']['failed_attempts']) for nm in 'AB'})
