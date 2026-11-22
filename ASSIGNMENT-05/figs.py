import json, math
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.spines.top':False,'axes.spines.right':False})
OUT='../img/'
C1,C2,C3,G='#1F3864','#2F5496','#C55A11','#7F7F7F'
b1=json.load(open('res_b1.json'));b2=json.load(open('res_b2.json'));b3=json.load(open('res_b3.json'));b4=json.load(open('res_b4.json'))
def box(ax,x,y,w,h,t,fc='#DEEAF6',ec=C2,fs=8.5,bold=False):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.02,rounding_size=0.08',fc=fc,ec=ec,lw=1.2))
    ax.text(x+w/2,y+h/2,t,ha='center',va='center',fontsize=fs,fontweight='bold' if bold else 'normal',wrap=True)
def arr(ax,a,b,t='',col=G,rad=0.0,ty=0.0):
    ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=11,lw=1.2,color=col,connectionstyle=f'arc3,rad={rad}'))
    if t: ax.text((a[0]+b[0])/2,(a[1]+b[1])/2+0.12+ty,t,fontsize=7.5,ha='center',color=col,style='italic')
# F1 architecture
fig,ax=plt.subplots(figsize=(8.2,4.6));ax.set_xlim(0,10);ax.set_ylim(0,6);ax.axis('off')
box(ax,0.2,4.5,2.0,1.0,'Sensor source\n(BODY_SENSORS)','#FFF2CC','#BF9000')
box(ax,3.0,4.5,2.2,1.0,'CollectService\n(foreground service)','#DEEAF6')
box(ax,6.0,4.5,2.0,1.0,'Local encrypted\nstore (Room+Keystore)','#E2EFDA','#548235')
box(ax,3.0,2.4,2.2,1.0,'Scheduler / Gatekeeper\n(feasibility test)','#FCE4D6',C3,bold=True)
box(ax,6.0,2.4,2.0,1.0,'UploadWorker\n(WorkManager)','#DEEAF6')
box(ax,8.5,2.4,1.4,1.0,'Backend\n(TLS)','#EDEDED',G)
box(ax,0.2,2.4,2.2,1.0,'Constraint inputs\nbattery | Doze | net\npermission | login','#FFF2CC','#BF9000',fs=8)
box(ax,3.0,0.4,2.2,1.0,'AlertReceiver\n(ordered broadcast)','#DEEAF6')
box(ax,6.0,0.4,2.0,1.0,'Notification\n(user, local)','#E2EFDA','#548235')
arr(ax,(2.2,5.0),(3.0,5.0),'explicit Intent');arr(ax,(5.2,5.0),(6.0,5.0),'write')
arr(ax,(7.0,4.5),(4.6,3.4),'enqueue(item)',rad=0.15)
arr(ax,(2.4,2.9),(3.0,2.9),'state');arr(ax,(5.2,2.9),(6.0,2.9),'start if feasible')
arr(ax,(8.0,2.9),(8.5,2.9),'HTTPS')
arr(ax,(4.1,2.4),(4.1,1.4),'',col=C3);ax.text(4.25,1.9,'critical event\n(explicit Intent)',fontsize=7.5,color=C3,style='italic')
arr(ax,(5.2,0.9),(6.0,0.9),'show')
arr(ax,(4.1,4.5),(4.1,3.4),'',col=C3)
plt.tight_layout();plt.savefig(OUT+'f_a1_arch.png',dpi=200);plt.close()
# F2 trace timeline
tr=b1['trace']['log']
fig,ax=plt.subplots(2,1,figsize=(8.2,4.2),sharex=True,gridspec_kw={'height_ratios':[1,1.6]})
T=34;net=[2]*T
for t in range(6,10): net[t]=0
ax[0].step(range(T),net,where='post',color=C2);ax[0].set_yticks([0,2]);ax[0].set_yticklabels(['no net','good']);ax[0].axvspan(12,T,color='#FCE4D6',alpha=.6);ax[0].text(12.4,0.2,'Doze',color=C3,fontsize=8)
ax[0].axvline(26,color='#C00000',ls='--');ax[0].text(26.2,1.2,'logout',color='#C00000',fontsize=8)
ax[0].axvspan(20,22,color='#E2EFDA');ax[0].axvspan(30,32,color='#E2EFDA')
ev={'enqueue':[],'start':[],'deliver':[],'fail':[],'cancel':[]}
for t,b,n,d,m in tr:
    if 'enqueued' in m or 'critical event' in m: ev['enqueue'].append(t)
    elif m.startswith('START'): ev['start'].append(t)
    elif 'DELIVERED' in m: ev['deliver'].append(t)
    elif 'FAILED' in m: ev['fail'].append(t)
    elif 'logout' in m: ev['cancel'].append(t)
rowy={'enqueue':4,'start':3,'deliver':2,'fail':1,'cancel':0};col={'enqueue':C2,'start':'#548235','deliver':'#375623','fail':'#C00000','cancel':'#7030A0'}
for k,v in ev.items(): ax[1].scatter(v,[rowy[k]]*len(v),color=col[k],s=40,marker='o' if k!='fail' else 'X',zorder=3)
ax[1].set_yticks(list(rowy.values()));ax[1].set_yticklabels(list(rowy.keys()));ax[1].set_xlabel('tick (minutes)');ax[1].grid(axis='x',alpha=.25)
ax[0].set_title('Trace scenario: environment (top) and scheduler events (bottom)',fontsize=9)
plt.tight_layout();plt.savefig(OUT+'f_a15_trace.png',dpi=200);plt.close()
# F3 generic framework
fig,ax=plt.subplots(figsize=(8.2,3.3));ax.set_xlim(-0.2,10.4);ax.set_ylim(0,4.2);ax.axis('off')
xs=[0.0,2.1,4.2,6.3,8.4];labs=['Candidates(State)\n(items / syncs / pushes)','Order by\nselection key','Feasible(c, State)?\nconstraint test','Apply(c)\nenqueue / start / send','Goal(State)?\nor stuck']
for x,l in zip(xs,labs): box(ax,x,1.9,1.7,1.2,l,'#DEEAF6' if x!=4.3 else '#FCE4D6',C2 if x!=4.3 else C3,fs=8)
for a,b in zip(xs[:-1],xs[1:]): arr(ax,(a+1.7,2.5),(b,2.5))
box(ax,2.2,0.2,2.6,0.9,'Defer(c): keep, re-check\nwhen the condition changes','#FFF2CC','#BF9000',fs=8)
box(ax,5.4,0.2,3.0,0.9,'Undo(c): cancel / failure -> release\nlocks, wipe temp data, roll back','#E2EFDA','#548235',fs=8)
arr(ax,(5.1,1.9),(3.6,1.1),'no',col=C3);arr(ax,(7.2,1.9),(7.0,1.1),'fail/cancel',col='#548235')
ax.plot([9.25,9.25,0.85,0.85],[3.1,3.75,3.75,3.1],color=G,lw=1.2);ax.text(5,3.85,'next round',fontsize=7.5,ha='center',color=G,style='italic')
plt.tight_layout();plt.savefig(OUT+'f_a3_framework.png',dpi=200);plt.close()
# F4 control loop
fig,ax=plt.subplots(figsize=(8.2,3.0));ax.set_xlim(-0.3,10.3);ax.set_ylim(0,3.6);ax.axis('off')
box(ax,0.0,1.2,2.3,1.1,'Render segment\nconfig (q, cache,\nprefetch)','#DEEAF6',fs=8)
box(ax,3.0,1.2,1.9,1.1,'Measure\nframe time, battery','#FFF2CC','#BF9000',fs=8)
box(ax,5.6,1.2,2.3,1.1,'Selection rule\n(jank / headroom /\nlow battery)','#FCE4D6',C3,fs=8)
box(ax,8.4,1.2,1.7,1.1,'Update\nconfig, evict','#E2EFDA','#548235',fs=8)
for a,b in [(2.3,3.0),(4.9,5.6),(7.9,8.4)]: arr(ax,(a,1.75),(b,1.75))
ax.plot([9.25,9.25,1.15,1.15],[1.2,0.45,0.45,1.2],color=G,lw=1.2);ax.text(5,0.5,'next segment',fontsize=7.5,ha='center',color=G,style='italic')
ax.text(5,3.1,'Steady state: configuration unchanged for 2 consecutive segments',ha='center',fontsize=8.5,color=C1)
plt.tight_layout();plt.savefig(OUT+'f_a5_loop.png',dpi=200);plt.close()
# F5 B1 bars
e=b1['ensemble'];fig,ax=plt.subplots(1,4,figsize=(8.4,2.8))
for a,(k,t) in zip(ax,[('ok','Successful uploads'),('wasted_mb','Wasted MB (aborted transfers)'),('residual','Residual backlog (items)'),('crit_lat_mean','Mean critical latency (ticks)')]):
    v=[e['fifo'][k][0],e['prio'][k][0]];s=[e['fifo'][k][1],e['prio'][k][1]]
    a.bar(['FIFO','Priority'],v,yerr=s,color=[G,C2],capsize=3);a.set_title(t,fontsize=8)
plt.tight_layout();plt.savefig(OUT+'f_b1_compare.png',dpi=200);plt.close()
# F6 B2
sw=b2['sweep'];Ns=sorted(sw,key=int);fig,ax=plt.subplots(1,3,figsize=(8.6,2.9))
for nm,c in (('A',C2),('B',C3)):
    ax[0].plot([int(n) for n in Ns],[sw[n][nm]['prio']['ok']/int(n)*100 for n in Ns],'-o',color=c,label='Workload '+nm)
    ax[1].plot([int(n) for n in Ns],[sw[n][nm]['prio']['defer_ticks'] for n in Ns],'-o',color=c)
ax[0].set_title('Delivered (% of N)',fontsize=8.5);ax[0].legend(fontsize=7);ax[1].set_title('Deferral ticks',fontsize=8.5);ax[1].set_yscale('log')
names=['A','B','C1 (B timing, A sizes)','C2 (A timing, B sizes)'];lab=['A','B','C1','C2']
ax[2].bar(lab,[b2[n]['prio']['ok']/2 for n in names],color=[C2,C3,'#BF9000','#548235']);ax[2].set_title('Delivered % at N=200 (ablation)',fontsize=8.5)
for a in ax[:2]: a.set_xlabel('N (items)')
plt.tight_layout();plt.savefig(OUT+'f_b2.png',dpi=200);plt.close()
# F7 B3
sc=b3['scale'];fig,ax=plt.subplots(1,2,figsize=(8.4,3.0))
S=[r['S'] for r in sc]
ax[0].plot(S,[math.log10(r['brute_ev']) if isinstance(r['brute_ev'],int) else math.log10(float(r['brute_ev'])) for r in sc],'-o',color=C3,label='exhaustive K^S')
ax[0].plot(S,[math.log10(r['dp_ev']) for r in sc],'-s',color=C2,label='exact DP')
ax[0].plot(S,[math.log10(r['greedy_ev']) for r in sc],'-^',color='#548235',label='adaptive');ax[0].set_xscale('log');ax[0].set_xlabel('feed segments S');ax[0].set_ylabel('log10 configurations evaluated');ax[0].legend(fontsize=7)
ax[1].bar([str(r['S']) for r in sc],[r['gap']*100 for r in sc],color=C2);ax[1].set_xlabel('feed segments S');ax[1].set_ylabel('adaptive cost above optimum (%)')
plt.tight_layout();plt.savefig(OUT+'f_b3.png',dpi=200);plt.close()
# F8 B4
fig,ax=plt.subplots(1,2,figsize=(8.4,3.0))
ax[0].hist(b4['absgaps'],bins=30,color=C2);ax[0].set_xlabel('cost above exhaustive optimum (points)');ax[0].set_ylabel('devices (of 4864)')
nm=[s['dev']['name'].split(' ')[0] for s in b4['sample']];x=range(len(nm))
ax[1].bar([i-.2 for i in x],[s['heur']['batt_use'] for s in b4['sample']],.4,color=C2,label='heuristic');ax[1].bar([i+.2 for i in x],[s['opt']['batt_use'] for s in b4['sample']],.4,color=C3,label='exhaustive')
ax[1].set_xticks(list(x));ax[1].set_xticklabels(nm);ax[1].set_ylabel('battery used per clip (%)');ax[1].legend(fontsize=7)
plt.tight_layout();plt.savefig(OUT+'f_b4.png',dpi=200);plt.close()
