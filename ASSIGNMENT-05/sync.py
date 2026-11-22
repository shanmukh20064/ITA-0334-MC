"""Task A2: naive SyncAll vs incremental constraint-aware synchronisation (5-record instance)."""
import itertools, json
REC={ # id: (name, priority, size MB, sensitive, encrypted)
 'R1':('vital-sign alert',0,0.1,True,True),
 'R2':('daily summary',2,4.0,True,False),
 'R3':('firmware debug log',3,8.0,False,False),
 'R4':('ECG strip',1,2.0,True,True),
 'R5':('step count',3,0.5,False,False)}
STORE_ORDER=['R5','R3','R2','R4','R1']       # insertion order in LocalStore
VAL={0:100,1:40,2:20,3:5}
CTX=dict(net='poor/metered',mb_per_min=1.0,byte_budget=3.0,batt=18.0,batt_floor=10.0,pct_per_mb=1.5,keystore=True,fail_after_mb=5.0)
def naive():
    sent=0.0; log=[]; wasted=0.0; leak=[]; t=0.0; up=[]
    for r in STORE_ORDER:
        n,p,s,sens,enc=REC[r]
        if sent+s>CTX['fail_after_mb'] and not any(x[0]=='fail' for x in log):
            part=CTX['fail_after_mb']-sent; sent+=part; wasted+=part; t+=part/CTX['mb_per_min']
            log.append(('fail',r,f'network failed after {part:.1f} MB of {s} MB; CONTINUE')); continue
        sent+=s; t+=s/CTX['mb_per_min']
        if sens and not enc: leak.append(r)
        up.append((r,round(t,1))); log.append(('up',r,f'uploaded, finished at t={t:.1f} min'))
    return dict(bytes=round(sent,2),wasted=round(wasted,2),leak=leak,uploaded=up,log=log,
                energy=round(sent*CTX['pct_per_mb'],1),over_budget=round(sent-CTX['byte_budget'],2))
def feasible_upload(r,used,energy):
    n,p,s,sens,enc=REC[r]
    if sens and not enc and not CTX['keystore']: return False,'plaintext sensitive & no key'
    if used+s>CTX['byte_budget']+1e-9: return False,f'bytes {used+s:.1f}>{CTX["byte_budget"]}'
    if CTX['batt']-(energy+s*CTX['pct_per_mb'])<CTX['batt_floor']: return False,'battery floor'
    return True,'ok'
def must_not_defer(r): return REC[r][1]==0
ORDER=sorted(REC,key=lambda r:(REC[r][1],REC[r][2]))
def dfs(prune=True):
    nodes=[0]; best=[-1,None]; trace=[]; pruned=[]
    def go(i,used,energy,val,plan):
        nodes[0]+=1
        if i==len(ORDER):
            if val>best[0]: best[0]=val; best[1]=list(plan)
            return
        r=ORDER[i]; n,p,s,sens,enc=REC[r]
        for act in ('UPLOAD','DEFER','DISCARD'):
            if prune:
                if act=='UPLOAD':
                    ok,why=feasible_upload(r,used,energy)
                    if not ok: pruned.append((i,r,act,tuple(plan),why)); continue
                if act!='UPLOAD' and must_not_defer(r):
                    feas,_=feasible_upload(r,used,energy)
                    if feas: pruned.append((i,r,act,tuple(plan),'critical record cannot be deferred/discarded while feasible')); continue
                # optimistic bound: even uploading everything left cannot beat the incumbent
                rest=sum(VAL[REC[x][1]] for x in ORDER[i+1:])
                if val+rest<=best[0] and act!='UPLOAD': pruned.append((i,r,act,tuple(plan),f'bound {val+rest}<=incumbent {best[0]}')); continue
            if act=='UPLOAD':
                go(i+1,used+s,energy+s*CTX['pct_per_mb'],val+VAL[p],plan+[(r,'U')])
            else:
                go(i+1,used,energy,val,plan+[(r,act[0])])
    go(0,0.0,0.0,0,[])
    return dict(nodes=nodes[0],best_val=best[0],best=best[1],pruned=pruned)
def exhaustive():
    cnt=0; ok=0; best=-1
    for acts in itertools.product('UDX',repeat=len(ORDER)):
        cnt+=1; used=0;energy=0;val=0;good=True
        for r,a in zip(ORDER,acts):
            n,p,s,sens,enc=REC[r]
            if a=='U':
                f,_=feasible_upload(r,used,energy)
                if not f: good=False;break
                used+=s;energy+=s*CTX['pct_per_mb'];val+=VAL[p]
            elif p==0: good=False;break
        if good:
            ok+=1; best=max(best,val)
    return dict(leaves=cnt,valid=ok,best_val=best)
if __name__=='__main__':
    nv=naive(); p=dfs(True); u=dfs(False); ex=exhaustive()
    res=dict(naive=nv,pruned=dict(nodes=p['nodes'],best=p['best'],best_val=p['best_val'],pruned=p['pruned'][:40],npruned=len(p['pruned'])),
             unpruned_nodes=u['nodes'],exhaustive=ex,order=ORDER)
    json.dump(res,open('res_a2.json','w'),indent=1)
    print(nv); print(p['nodes'],p['best'],p['best_val'],len(p['pruned'])); print(u['nodes'],ex)
    for x in p['pruned'][:12]: print(x)
