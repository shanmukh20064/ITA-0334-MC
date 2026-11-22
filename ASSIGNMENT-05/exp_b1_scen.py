import random
from bgsched import *
def mk(i,t,kind,size,sens=True,enc=False): return Item(i,t,kind,size,sens,enc)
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
