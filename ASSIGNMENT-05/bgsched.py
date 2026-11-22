"""Constraint-aware background-work scheduler (simulation of the Task A1 design).
Language: Python 3 (JVM/Android not required; WorkManager is *modelled*, not run).
1 tick = 1 minute of device time."""
import random, json, math
from dataclasses import dataclass, field

PRIO = {'critical':0,'high':1,'normal':2,'bulk':3}
WMAX = 3            # max concurrent workers
BW = {0:0.0, 1:1.0, 2:6.0}   # MB/min for net state: none / poor(metered) / good(unmetered)
MIN_BATT = {'critical':5,'high':10,'normal':20,'bulk':30}   # % unless charging
TTL = {'critical':10**9,'high':180,'normal':120,'bulk':90}  # minutes before data is stale
WINDOW = 2          # doze maintenance window length (ticks) every 10 ticks
EXPEDITED_QUOTA = 6 # critical uploads allowed inside doze per run

@dataclass
class Item:
    id:int; arrive:int; kind:str; size:float; sensitive:bool; encrypted:bool
    rem:float=0.0; state:str='new'; tries:int=0; next_ok:int=0
    started:int=-1; done:int=-1; sent_total:float=0.0; deferred_ticks:int=0
    needs_perm:bool=True
    def __post_init__(self): self.rem=self.size

@dataclass
class Env:
    T:int
    net:list            # per tick 0/1/2
    doze:list           # per tick bool
    charging:list       # per tick bool
    b0:float=80.0
    perm_revoke:int=10**9    # tick at which BODY_SENSORS permission is revoked
    logout:int=10**9

def in_window(t): return (t%10) < WINDOW

class Sim:
    def __init__(self, items, env, strategy='fifo', log=False):
        self.items=sorted(items,key=lambda i:(i.arrive,i.id)); self.env=env; self.strategy=strategy
        self.batt=env.b0; self.peak=0; self.log=[] ; self.want_log=log
        self.enq=0; self.cancel=0; self.ok=0; self.wasted=0.0; self.leak=0
        self.defer_ticks=0; self.deferred_items=set(); self.fail_attempts=0
        self.exp_used=0; self.notified=0; self.battery_used=0.0; self.evals=0
        self.up_spell=[]; self._cur=0; self.ewma=8.0; self.crit_lat=[]
        self.pending=[]; self.active=[]; self.bytes_up=0.0; self.after_revoke_uploads=0
        self.after_logout_uploads=0
    def L(self,t,msg):
        if self.want_log: self.log.append((t,round(self.batt,1),self.env.net[t],int(self.env.doze[t]),msg))
    # ---------------- feasibility test (identical for both strategies)
    def feasible(self,it,t,n_active):
        e=self.env
        if t>=e.logout: return False,'logged-out'
        if it.needs_perm and t>=e.perm_revoke: return False,'permission'
        if it.sensitive and not it.encrypted: return False,'needs-encrypt'
        crit = it.kind=='critical'
        if e.net[t]==0: return False,'no-network'
        if not crit and e.net[t]<2: return False,'metered'
        if not (e.charging[t] or self.batt>=MIN_BATT[it.kind]): return False,'battery'
        if e.doze[t]:
            if crit:
                if self.exp_used>=EXPEDITED_QUOTA: return False,'doze-quota'
            elif not in_window(t): return False,'doze'
        if n_active>=WMAX: return False,'capacity'
        return True,'ok'
    def order(self,cands,t):
        if self.strategy=='fifo': return sorted(cands,key=lambda i:(i.arrive,i.id))
        # priority heuristic: class first, then shortest remaining airtime, then age
        return sorted(cands,key=lambda i:(PRIO[i.kind], i.rem, i.arrive,i.id))
    def admit_ok(self,it,t,n_active):
        """Version-2-only airtime test: only start if the transfer is expected to finish
        before the current good-network spell / doze window ends."""
        if self.strategy=='fifo' or it.kind=='critical': return True
        share=BW[self.env.net[t]]/(n_active+1)
        need=it.rem/share if share>0 else 1e9
        if self.env.doze[t]:
            left=WINDOW-(t%10)
            return need<=left
        return need<=self.ewma   # memoryless: expected remaining spell = mean spell
    def run(self):
        e=self.env; idx=0
        for t in range(e.T):
            # network-spell bookkeeping (for V2 estimator)
            if e.net[t]==2: self._cur+=1
            elif self._cur>0: self.up_spell.append(self._cur); self.ewma=0.7*self.ewma+0.3*self._cur; self._cur=0
            # arrivals
            while idx<len(self.items) and self.items[idx].arrive<=t:
                it=self.items[idx]; idx+=1; self.enq+=1; it.state='queued'; self.pending.append(it)
                if it.kind=='critical': self.notified+=1; self.L(t,f'critical event #{it.id}: local notification shown, upload queued')
                else: self.L(t,f'sensor batch #{it.id} ({it.kind},{it.size:.1f}MB) enqueued')
            # global cancellations: logout / permission revoked (undo: wipe local copy, abort in flight)
            if t==e.logout or t==e.perm_revoke:
                why='user logout' if t==e.logout else 'permission revoked'
                for it in list(self.active):
                    if (t==e.logout) or it.needs_perm:
                        self.wasted+=it.sent_total; self.active.remove(it); it.state='cancelled'; self.cancel+=1
                        self.L(t,f'{why}: ABORT in-flight #{it.id} ({it.sent_total:.1f}MB already sent is wasted)')
                for it in list(self.pending):
                    if (t==e.logout) or it.needs_perm:
                        self.pending.remove(it); it.state='cancelled'; self.cancel+=1
                self.L(t,f'{why}: queue purged, local plaintext wiped')
            # stale data expiry
            for it in list(self.pending):
                if t-it.arrive>TTL[it.kind]:
                    self.pending.remove(it); it.state='expired'; self.cancel+=1; self.L(t,f'#{it.id} expired (stale) -> cancelled')
            # encryption stage (keystore) for sensitive unencrypted items: 1 tick, cheap
            for it in self.pending:
                if it.sensitive and not it.encrypted and t<e.logout and not (it.needs_perm and t>=e.perm_revoke):
                    it.encrypted=True; self.batt-=0.01; self.battery_used+=0.01; self.L(t,f'#{it.id} encrypted with Keystore key (sensitive)')
            # in-flight progress / failures
            n=len(self.active)
            for it in list(self.active):
                crit=it.kind=='critical'
                netok = e.net[t]>0 and (crit or (e.net[t]==2 and (not e.doze[t] or in_window(t))))
                if not netok:
                    self.wasted+=it.sent_total; self.fail_attempts+=1
                    it.rem=it.size; it.sent_total=0; it.tries+=1; it.next_ok=t+min(8,2**it.tries)
                    self.active.remove(it); self.pending.append(it); it.state='queued'
                    self.L(t,f'transfer #{it.id} FAILED (net/doze) -> retry in {min(8,2**it.tries)} ticks')
                    continue
                share=BW[e.net[t]]/max(1,n); mv=min(it.rem,share)
                it.rem-=mv; it.sent_total+=mv; self.bytes_up+=mv
                c=0.03+0.04*mv; self.batt-=c; self.battery_used+=c
                if it.sensitive and not it.encrypted: self.leak+=1
                if t>=e.perm_revoke and it.needs_perm: self.after_revoke_uploads+=1
                if t>=e.logout: self.after_logout_uploads+=1
                if it.rem<=1e-9:
                    it.state='done'; it.done=t; self.ok+=1; self.active.remove(it)
                    if it.kind=='critical': self.crit_lat.append(t-it.arrive)
                    self.L(t,f'#{it.id} DELIVERED ({it.kind}, latency {t-it.arrive})')
            # selection of new work
            cands=[i for i in self.pending if i.next_ok<=t]
            for it in self.order(cands,t):
                self.evals+=1
                ok,why=self.feasible(it,t,len(self.active))
                if why=='capacity': continue
                if not ok:
                    self.defer_ticks+=1; it.deferred_ticks+=1; self.deferred_items.add(it.id); continue
                if not self.admit_ok(it,t,len(self.active)):
                    self.defer_ticks+=1; it.deferred_ticks+=1; self.deferred_items.add(it.id); continue
                self.pending.remove(it); self.active.append(it); it.state='running'
                if it.started<0: it.started=t
                if e.doze[t] and it.kind=='critical': self.exp_used+=1
                self.L(t,f'START #{it.id} ({it.kind}, {it.size:.1f}MB) [{len(self.active)} workers]')
            self.peak=max(self.peak,len(self.active))
            # battery
            self.batt+= 0.3 if e.charging[t] else -0.02
            self.batt=max(0.0,min(100.0,self.batt))
        # end of run: anything still pending/active is residual backlog
        resid=[i for i in self.items if i.state in ('queued','running','new')]
        return self.summary(resid)
    def summary(self,resid):
        crit=[i for i in self.items if i.kind=='critical']
        cd=[i for i in crit if i.state=='done']
        return dict(strategy=self.strategy,enqueued=self.enq,deferred_items=len(self.deferred_items),
            defer_ticks=self.defer_ticks,cancelled=self.cancel,ok=self.ok,peak=self.peak,
            residual=len(resid),residual_mb=round(sum(i.rem for i in resid),1),
            wasted_mb=round(self.wasted,1),failed_attempts=self.fail_attempts,
            leak=self.leak,after_revoke=self.after_revoke_uploads,after_logout=self.after_logout_uploads,
            crit_total=len(crit),crit_delivered=len(cd),
            crit_lat_mean=round(sum(self.crit_lat)/len(self.crit_lat),2) if self.crit_lat else None,
            crit_lat_max=max(self.crit_lat) if self.crit_lat else None,
            battery_used=round(self.battery_used,2),batt_end=round(self.batt,1),evals=self.evals,
            mb_up=round(self.bytes_up,1))

# ---------------- environment / workload generators
def flat_env(T,net=2,doze=False,charging=False,b0=90):
    return Env(T,[net]*T,[doze]*T if isinstance(doze,bool) else doze,[charging]*T if isinstance(charging,bool) else charging,b0)

def gen_items(rng,n,T,mix=(0.1,0.25,0.4,0.25),size_rng=None,sens=0.5,spread=None):
    kinds=['critical','high','normal','bulk']
    sz={'critical':(0.05,0.3),'high':(0.3,1.5),'normal':(0.5,3.0),'bulk':(2.0,8.0)}
    if size_rng: sz=size_rng
    its=[]
    for i in range(n):
        k=rng.choices(kinds,mix)[0]
        t=rng.randrange(0,int(T*0.8)) if spread is None else spread(rng,i)
        s=rng.uniform(*sz[k]); sensitive=rng.random()<sens
        its.append(Item(i,t,k,round(s,2),sensitive,encrypted=not sensitive and rng.random()<0.5))
    return its

def flappy_env(rng,T,p_up=0.55,mean_spell=6,doze_from=None,b0=45,charge_every=None):
    net=[]; state=2
    while len(net)<T:
        L=max(1,int(rng.expovariate(1/mean_spell)))
        state=2 if rng.random()<p_up else rng.choice([0,0,1])
        net+= [state]*L
    net=net[:T]
    doze=[ (doze_from is not None and t>=doze_from) for t in range(T)]
    ch=[False]*T
    return Env(T,net,doze,ch,b0)
