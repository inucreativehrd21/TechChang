"""실제 위치와 지형 위에서 여섯 장수가 스스로 움직이며 싸우는 전투 엔진이에요.
0.1초 단위로 돌고, 발자취(0.2초마다)와 사건 기록만 돌려준다. 좌표는 x 0~1200, y 0~675(장수 키 100). 화면에서 위아래 1은 실제로 1.6."""
from random import Random
from math import hypot, sqrt, cos, sin
import json, os
from .samguk_passive import PAS, KIND
HERE=os.path.dirname(os.path.abspath(__file__))
def read(name):
    with open(os.path.join(HERE,name),encoding='utf-8') as f: return json.load(f)
MAPS=read('samguk_field_maps.json')
MOVES=read('samguk_field_moves.json')                                  # 장수마다 [맞는 때, 끝나는 때, 나아가는 거리, 닿는 거리]: 가까이 치는 동작 둘과 멀리 쏘는 동작 하나, 그리고 고유 기술의 종류(M). 화면의 동작에서 잰 값이에요
MOTIF={c:v[3] for c,v in MOVES.items()}
DT,K,ACC=.1,1.6,1150.
# 고유 기술: kind 정면(격돌 가능)/설치/교란/지원, 모으기, 거두기, 위력, 닿는 모양(arc 앞, ring 둘레, line 꿰뚫기, lane 앞쪽 띠, spot 땅 한 곳, cone 함성, one 한 명)
M={
 'slash':  dict(kind='front',cast=1.42,tail=1.0,pw=128,shape='arc',a=178,b=62,go=131,dx=44,push=34),
 'multi':  dict(kind='front',cast=1.62,tail=.95,pw=106,shape='ring',a=165,b=0,go=157,dx=52,push=34),
 'charge': dict(kind='front',cast=.98,tail=.9,pw=130,shape='line',a=270,b=44,go=205,dx=150,push=90),
 'thrust': dict(kind='front',cast=1.1,tail=.8,pw=88,shape='line',a=230,b=40,go=170,dx=60,push=34),
 'daggers':dict(kind='front',cast=1.0,tail=.8,pw=143,shape='line',a=330,b=40,go=240,dx=0,push=0),
 'wave':   dict(kind='front',cast=1.4,tail=1.0,pw=112,shape='line',a=380,b=52,go=230,dx=0,push=50),
 'volley': dict(kind='front',cast=1.3,tail=.8,pw=75,shape='spot',a=130,b=0,go=330,dx=0,push=0,far=1),
 'snipe':  dict(kind='front',cast=1.4,tail=.8,pw=102,shape='one',a=620,b=0,go=380,dx=0,push=12,far=1),
 'fire':   dict(kind='field',cast=1.28,tail=1.25,pw=94,shape='lane',a=440,b=80,go=230,dx=0,push=22,burn=7),
 'bolt':   dict(kind='field',cast=1.5,tail=1.2,pw=116,shape='spot',a=150,b=0,go=330,dx=0,push=0),
 'siege':  dict(kind='field',cast=1.3,tail=1.0,pw=216,shape='spot',a=122,b=0,go=330,dx=0,push=30,stun=1.1,crush=1),
 'ambush': dict(kind='field',cast=1.1,tail=.9,pw=223,shape='spot',a=118,b=0,go=330,dx=0,push=0,stun=1.3),
 'bagua':  dict(kind='hex',cast=1.62,tail=1.45,pw=113,shape='spot',a=150,b=0,go=330,dx=0,push=20,weak=.78,delay=1.2),
 'roar':   dict(kind='hex',cast=1.3,tail=1.15,pw=100,shape='cone',a=275,b=0,go=130,dx=0,push=60,weak=.82,stun=.6),
 'moon':   dict(kind='hex',cast=1.3,tail=1.0,pw=170,shape='one',a=480,b=0,go=330,dx=0,push=0,delay=2.,stun=.7),
 'poison': dict(kind='hex',cast=1.05,tail=1.0,pw=202,shape='spot',a=122,b=0,go=330,dx=0,push=0,burn=15,weak=.8),
 'wall':   dict(kind='aid',cast=1.2,tail=.9,pw=48,shield=.12,n=2),'shields':dict(kind='aid',cast=1.1,tail=.9,pw=62,shield=.18,n=1),
 'supply': dict(kind='aid',cast=1.2,tail=.9,pw=46,heal=.09,n=3),'bloom':dict(kind='aid',cast=1.3,tail=1.0,pw=53,heal=.04,n=3,buff=1.12),
 'talisman':dict(kind='aid',cast=1.2,tail=.9,pw=77,shield=.21,n=1)}
KP=dict(front=1.,field=1.,hex=1.,aid=1.); AIDX=1.                     # 계열마다 더 곱하는 값
ORD=((330.,210.,0.),(90.,170.,0.),(0.,170.,70.))                          # 노리는 순서(거리로 셈): 창병은 궁병→방패병→창병, 방패병은 궁병→창병→방패병, 궁병은 창병→궁병→방패병
P=dict(pw=30.,power=1.6,gap=1.5,cd=10.5,spot=2.,limit=50.,dusk=25.,grow=.05,solo=1.3,cap=.45,edge=.10,open_hp=.05,open_morale=.03,high=1.1,woods=.75,slow=.62,part=.6,flank=1.12,room=118.,crowd=175.,hunt=60.,snag=1.24,wet=34.,sway=1.6,meet=2.6,climb=.8,pin=130.,held=.45,
 dodge=1.,read=1.,cut=1.,clash=1.,guard=1.,retreat=1.,kite=1.)
# 전역·영지전(병사): 기준 병사 수, 표시 배수, 데려간 인원의 몫, 고유 기술에서 남은 병사의 몫, 상성, 병종별 받는 피해와 기본 공격
W=dict(close=170.,catch=1.35,std=1200.,show=10/3,qb=1.,qs=.5,ws=.5,adv=1.6,dis=.7,half=.8,take=(1.,.9,1.),give=(1.12,1.,.9),pw=1.72,power=1.60,aid=.75)
GO=dict(s=P['slow'],r=P['climb'])                                       # 참호와 비탈길에서는 발이 느려져요
# 대장전: 병사 없이 1대1이라 자리다툼이 짧고 기술이 자주 나오게 해요. heal 이긴 장수가 되찾는 체력, limit 한 대결의 시간
RELAY=dict(P=dict(pw=45.,power=2.4,cd=7.,dusk=7.,grow=.15,spot=.6,clash=1.9,read=.2,cut=.6),KP=dict(front=1.1,field=1.35,hex=1.75,aid=1.2),AIDX=.8,heal=.4,limit=18.)
# 여포의 광폭화: up 포효하고 뛰어오를 때, spin 돌려 벨 때, free 다시 움직일 때(발동하고 몇 초), by 상대와의 거리, far 한 번에 뛰는 거리, hit 내리찍기와 돌려 베기의 [닿는 거리, 위력, 비틀거림, 밀어냄]
RAGE=dict(up=.5,spin=1.4,free=1.7,by=78.,far=430.,hit=((125.,.2,.5,16),(135.,.16,.46,54)))
def move(v): return dict(hit=v[0],free=v[0]+.2,dur=v[1],dx=v[2],R=max(v[3],70.)+2)

class Field:
    """칸 지도: 갈 수 있는지, 쏠 수 있는지, 돌아가는 길."""
    def __init__(s,name):
        d=MAPS[name]; s.name=name; s.g=''.join(d['grid']); s.b=''.join(d['wide']); s.fuel=d['fuel']; s.start=d['start']; s.n=[tuple(p) for p in d['nodes']]; s.wet='~' in s.g; s.perch=s.perches()
        n=len(s.n); s.D=[[0. if i==j else hypot(p[0]-q[0],(p[1]-q[1])*K) if s.line(*p,*q) else 1e9 for j,q in enumerate(s.n)] for i,p in enumerate(s.n)]
        for m in range(n):
            for i in range(n):
                e=s.D[i][m]
                for j in range(n):
                    if e+s.D[m][j]<s.D[i][j]: s.D[i][j]=e+s.D[m][j]
    def at(s,x,y): return s.g[int(y/15)*80+int(x/15)]
    def free(s,x,y): return 0<x<1200 and 0<y<675 and s.b[int(y/15)*80+int(x/15)]=='.'
    def ok(s,x0,y0,x1,y1): return s.free(x1,y1) and s.line(x0,y0,x1,y1)                       # 도착할 자리뿐 아니라 지나가는 자리까지 땅이어야 해요
    def reach(s,a,b): return s.line(a.x,a.y,b.x,b.y,'~#f')                                     # 사이에 물·바위·목책·벼랑이 없는지(손이 닿는지)
    def slide(s,x,y,dx):                                                                     # 막히기 전까지만 옆으로
        n=int(abs(dx)/8)+1
        for _ in range(n):
            if not s.ok(x,y,x+dx/n,y): break
            x+=dx/n
        return x
    def route(s,x0,y0,x1,y1):                                                                # 걸어서 가는 길 전체(개전 달리기를 그릴 때)
        L=[[int(x0),int(y0)]]
        for _ in range(12):
            x0,y0,_=s.way(x0,y0,x1,y1); L.append([int(x0),int(y0)])
            if (x0,y0)==(x1,y1): break
        return L
    def line(s,x0,y0,x1,y1,no=None):
        dx,dy=x1-x0,y1-y0; n=int(max(abs(dx),abs(dy)*1.3)/11)+1; x0/=15; y0/=15; dx/=15*n; dy/=15*n
        if no:
            g=s.g
            for _ in range(n+1):
                if g[int(y0)*80+int(x0)] in no: return False
                x0+=dx; y0+=dy
            return True
        g=s.b
        for _ in range(n+1):
            if g[int(y0)*80+int(x0)]!='.': return False
            x0+=dx; y0+=dy
        return True
    def sight(s,x0,y0,x1,y1): return s.line(x0,y0,x1,y1,'#')
    def perches(s):                                                                          # 쏘기 좋은 자리: 높은 곳, 숲, 물·목책·벼랑·바위 바로 뒤
        L=[]
        for j in range(16,43):
            for i in range(4,76):
                if s.b[j*80+i]!='.': continue
                c=s.g[j*80+i]; w=3 if c=='h' else 2 if c=='w' else 1 if c not in'rs' and any(s.g[(j+b)*80+i+a] in'~#f' and 4<i+a<75 and 16<j+b<42 for a,b in((3,0),(-3,0),(0,2),(0,-2))) else 0
                if w: L.append((-w,(i*7+j*13)%31,(i+.5)*15,(j+.5)*15))
        K_=[]
        for _,_,x,y in sorted(L):
            if all(hypot(x-a,(y-b)*K)>74 for a,b in K_): K_.append((x,y))
        return K_
    def way(s,x0,y0,x1,y1):
        if not s.n or s.line(x0,y0,x1,y1): return x1,y1,hypot(x1-x0,(y1-y0)*K)
        A=[(hypot(p[0]-x0,(p[1]-y0)*K),i) for i,p in enumerate(s.n) if s.line(x0,y0,*p)]; B=[(hypot(p[0]-x1,(p[1]-y1)*K),i) for i,p in enumerate(s.n) if s.line(*p,x1,y1)]
        best=None
        for a,i in A:
            for b,j in B:
                e=a+s.D[i][j]+b
                if best is None or e<best[0]: best=(e,i,a)
        if best is None: return x0,y0,1e9
        if best[2]<16:                               # 이미 그 길목이면 다음 길목으로
            i=best[1]; nxt=min(((s.D[j][k]+b+hypot(s.n[j][0]-x0,(s.n[j][1]-y0)*K),j) for b,k in B for j in range(len(s.n)) if j!=i and s.line(x0,y0,*s.n[j])),default=None)
            if s.line(x0,y0,x1,y1): return x1,y1,best[0]
            if nxt: return *s.n[nxt[1]],best[0]
        return *s.n[best[1]],best[0]
    def snap(s,x,y):
        x=min(1155,max(45,x)); y=min(636,max(240,y))
        if s.free(x,y): return x,y
        for r in range(1,14):
            for a in range(12):
                X=x+cos(a*.5236)*r*15; Y=y+sin(a*.5236)*r*10
                if s.free(X,Y): return X,Y
        return x,y
_F={}
def field(name):
    if name not in _F: _F[name]=Field(name)
    return _F[name]
class U: pass
clamp=lambda v,a,b:a if v<a else b if v>b else v

def build(i,spec,side,F,OFF,motif,rng,bonus,hp0,reserve):
    code,slot,*r=spec; men=typ=None
    if len(r)==3: typ,men,rank=r; slot=slot%3+(3 if typ==2 else 0)
    else: rank=r[0] if r else 0
    q=rank if isinstance(rank,dict) else dict(hp=1+.04*rank,atk=1+.03*rank,open=3*rank)
    g=OFF[code]; u=U(); u.rig=g.get('rig',code); u.i,u.code,u.side,u.slot,u.g,u.mk,u.m,u.mod=i,code,side,slot,g,motif[code],M[motif[code]],q
    u.x,u.y=F.snap(*F.start[side][slot]); u.f=1 if side==0 else -1; u.vx=u.vy=0.; u.back=slot>2; u.pin=0.; u.mark=None; u.told=-9.
    u.typ,u.men=typ,men; base=(312+1.9*g['lead']+q.get('hpf',0))*q.get('hp',1)*bonus[1]
    if men is None: u.max=u.hp=base
    else: u.per=base/W['std']; u.max=men*u.per; u.hp=u.max+reserve*u.per
    if hp0 is not None: u.hp=u.max*hp0
    war,intl,lead=g['war'],g['intl'],g['lead']; far=intl>war+4 or u.mk in('volley','snipe') or g['skill']=='archery'
    u.far=far and u.back or u.mk in('volley','snipe') or typ==2; u.cmd=typ==2 and not far      # 창을 쓰는 장수도 궁병을 이끌면 뒤에서 쏘기를 지휘해요
    a,b,shot=(move(v) for v in MOVES[u.rig][:3]); fan=u.rig=='zhugeliang'
    u.mv=[shot,b if fan else a] if u.far else [a,b]; u.near=None if not u.far else 0 if fan else 1            # near: 붙잡혔을 때 쓰는 근접 동작
    u.R=max(m['R'] for m in u.mv) if not u.far else 80.
    u.bold=clamp(.5+(war-intl)/130,.1,1.); u.wit=clamp((intl*.65+lead*.35-45)/52,.06,1.); u.agi=clamp((war*.6+lead*.2+intl*.2-45)/50,.1,1.)
    u.spd=205. if fan else 318. if g['skill'] in('cavalry','charge') else 285. if war>=60 else 250.
    u.basic=intl if u.far and intl>war else max(war,intl) if u.far else war; k=u.m['kind']
    u.stat=war if k=='front' and u.mk not in('wave','volley') else intl if k in('field','hex') and u.mk!='roar' else max(war,intl) if k=='front' or u.mk=='roar' else max(intl,lead,g['pol']); u.atk=bonus[0]*q.get('atk',1); u.basic+=q.get('basic',0); u.stat+=q.get('stat',0); u.sp,u.bp,u.cdk,u.tk,u.reg=q.get('sig',1),q.get('hit',1),q.get('cd',1),q.get('take',1),q.get('regen',0)
    u.cd=rng.uniform(3.2,6.6); u.nb=rng.uniform(0,.4); u.lock=u.stun=u.slow=0.; u.act=None; u.tgt=None; u.goal=None; u.mode='run'; u.plan=None; u.pt=0.; u.think=0.; u.ft=0.; u.side_t=0.; u.sd=0
    u.shield=0.; u.sh_t=0.; u.weak=1.; u.wk_t=0.; u.buff=1.; u.bf_t=0.; u.burn=0.; u.bn_t=0.; u.morale=1.; u.dg=0.; u.inv=0.; u.cnt=0.; u.rt=0.; u.kt=0.; u.combo=0; u.poise=0.; u.stg=0; u.rush=None; u.calm=0.; u.ready=0.; u.wet=0.
    u.ka=u.kd=u.ks=u.kr=u.kl=u.bk=1.; u.bs={}; u.nbuf=0; u.firm=u.undy=u.hd=u.hide=u.awe=u.vul=u.chm=u.acc=u.ct=u.run=u.par=u.dod=0.; u.awer=u.grud=u.pf=u.res=None; u.vk=u.next=u.big=u.cntk=1.; u.met=set(); u.mem={}; u.fear=set(); u.one=u.once=u.st=u.omen=u.brave=u.pierce=u.rear=u.pure=u.bait=u.np=u.lowed=0; u.shove=10; u.ran=False; u.sigt=u.hopt=-9.; u.mt=0.; u.link=(0.,0.); u.whl=(0,-9.); u.byw=None; u.byt=-9.; u.dash=170; u.ps={}; u.q=u.pd=None
    return u
def equip(u):                                  # 패시브 달기. 고유 패시브가 없는 장수는 별이 오르면 병종 패시브를 얻어요(mod['kind'])
    d=PAS.get(u.code) or u.mod.get('kind') and KIND.get(u.g['skill'])
    if d:
        u.ps=d['on']; u.q=d['q']; u.pd=d
        for k,v in d['flag'].items(): setattr(u,k,v if not isinstance(v,str) else (1+getattr(u.q,v)/100 if k=='cntk' else getattr(u.q,v)/100))
class Ctx: pass

def run(teams,OFF,motif,seed,field_='wuzhang',stance=(0,0),solo=True,log=False,counter=(1.,1.),bonus=((1,1),(1,1)),limit=None,hp0=None,reserve=(0,0),smart=(1,1),pas=(1,1),spent=(),line=None,rule=None,head=(None,None),trial=None,stop=None):
    # line=대장전 줄: lost 먼저 진 동료 수, bench 기다리는 동료 수, ghost 바로 앞 대결에서 진 장수. 1대1이라 동료에게 거는 패시브는 자신에게 걸려요.
    rng=Random(seed); F=field(field_); ev=[]; S=dict(sig=0,clash=0,draw=0,cut=0,ko=0,pas=0,sigdmg=0.,basdmg=0.,solo=0,dodge=0,parry=0,evade=0,back=0,cover=0,flank=0,punish=0,block=0,miss=0,basic=0,sighit=0,sigaim=0,wet=0)
    us=[]; war_=len(teams[0][0])==5
    for s in(0,1):
        for spec in teams[s]: us.append(build(len(us),spec,s,F,OFF,motif,rng,bonus[s],None if hp0 is None else hp0[s],reserve[s]))
    for u in us:
        if pas[u.side] if isinstance(pas,tuple) else u.i in pas: equip(u)
        if u.i in spent: u.once=u.lowed=1
        q=u.mod; u.dod+=q.get('dodge',0); u.par+=q.get('par',0); u.kl*=q.get('kl',1); u.cd-=q.get('cd0',0); u.spd*=q.get('spd',1)
        if 'rate' in q: u.bs['mod']=(9999.,1.,1.,1.,q['rate']); u.kr=q['rate']
        if 'shield' in q: u.shield=u.max*q['shield']; u.sh_t=12.
        if 'rush' in q: u.bs['rush']=(q['rush'][0],q['rush'][1],1.,q['rush'][2],1.); u.ka,u.ks=q['rush'][1],q['rush'][2]
    # head: 편마다 대표 장수가 몇 번째인지(없으면 무력이 가장 높은 장수), trial: 개전 일합에서 무력·통솔·지력을 보는 비율
    # rule: 대장전처럼 세기와 박자를 달리 쓰는 규칙(RELAY), stop: 임무가 정해지면 싸움을 멈추는 조건(호위 대표가 쓰러짐, 선봉을 꺾음)
    p={**P,**rule['P']} if rule else P; kp=rule['KP'] if rule else KP; aidx=rule['AIDX'] if rule else AIDX; t=0.; last=-9.; lead=[]; casts=[]; fires=[]; lim=limit or p['limit']; pwB=p['pw']*(W['pw'] if war_ else 1); pwS=p['power']*(W['power'] if war_ else 1)
    side=[[u for u in us if u.side==s] for s in(0,1)]; alive=lambda s:[u for u in side[s] if u.hp>0]
    num=(lambda u,v:max(0,int(round(v/u.per*W['show'])))) if war_ else (lambda u,v:max(0,int(round(v))))
    D=lambda a,b:hypot(a.x-b.x,(a.y-b.y)*K)
    def bits(u):                                                   # 화면에 보여 줄 상태: 1 화상 2 약화 4 불사 8 끄떡없음 16 다가가지 못함 32 숨음 64 홀림 128 굳음 256 기세
        b=(u.bn_t>t and u.burn>0)+2*(u.wk_t>t)+4*(u.undy>t)+8*(u.firm>t)+16*(u.awe>t)+32*(u.hide>t)+64*(u.chm>t)+128*(u.hd>t)+256*(u.ka>1.001) if u.hp>0 else 0
        return [b] if b else []
    def put(*e):
        if log: ev.append([round(t,2),*e])
    def atk(u,st): return (.70+st/190.)*u.buff*u.weak*u.ka*u.morale*u.atk*(1+max(0,t-p['dusk'])*p['grow'])
    def hurt(src,dst,pw,st,sig,k=1.,shot=False):
        d=pw*atk(src,st)*(1-dst.g['lead']/520.)*rng.uniform(.88,1.12)*k*(.97 if stance[dst.side]==2 else 1)*dst.tk*(src.sp if sig else src.bp)
        a,b=F.at(src.x,src.y),F.at(dst.x,dst.y)
        if a=='h' and b!='h': d*=p['high']
        if shot and b=='w': d*=p['woods']
        bo=1.                                                      # 힘을 모은 고유 기술은 한 번에 들어가는 상한도 올라가요(45% → 최대 65%)
        if on:
            fn=src.ps.get('atk'); d*=dst.kd; dst.byw,dst.byt=src,t
            if fn: bo=fn(e,src,src.q,dst,sig); d*=bo
            for o,fn in H['tatk'][src.side]:
                if o.hp>0: d*=fn(e,o,o.q,src,dst,sig)
            fn=dst.ps.get('dfn')
            if fn: d*=fn(e,dst,dst.q,src,sig)
            for o,fn in H['tdfn'][dst.side]:
                if o.hp>0: d*=fn(e,o,o.q,dst,src,sig)
            if dst.vul>t: d*=dst.vk
            if sig: d*=src.big; bo*=src.big
            else: d*=src.next; src.next=1.
        if war_:
            n=min(1.,src.hp/src.max) if src.undy<=t else .5; a0=src.men/W['std']; kt=(dst.typ-src.typ)%3; tri=W['adv'] if kt==1 else W['dis'] if kt==2 else 1.
            if D(src,dst)<W['close']:                               # 창병이 궁병에게 붙으면 형세가 뒤집혀요
                if src.typ==0 and dst.typ==2: tri=W['catch']
                elif src.typ==2 and dst.typ==0: tri=1.
            if sig: tri=1+(tri-1)*W['half']
            d*=W['take'][dst.typ]*tri*(a0**W['qs']*(1-W['ws']+W['ws']*n) if sig else W['give'][src.typ]*a0**W['qb']*n)
        d=min(d,dst.max*p['cap']*(clamp(bo,1.,1.45) if sig else 1.))
        if src.m.get('crush') and sig: dst.shield=0
        if on:
            for o,fn in H['soak'][dst.side]:
                if o.hp>0 and d>0: d=fn(e,o,o.q,dst,src,d,sig)
            if dst.undy>t: d=min(d,max(0.,dst.hp-1))
        q=min(dst.shield,d); dst.shield-=q; d=min(d-q,dst.hp); dst.hp-=d
        if dst.hp<1: d+=dst.hp; dst.hp=0
        S['sigdmg' if sig else 'basdmg']+=d; dst.calm=t
        if dst.hp<=0 and not spare(src,dst): fall(src,dst)
        if on and d>0:
            fn=src.ps.get('hit')
            if fn and src.hp>0: fn(e,src,src.q,dst,sig,d)
            src.pf=dst
            if dst.hp>0:
                fn=dst.ps.get('hurt')
                if fn: fn(e,dst,dst.q,src,sig,d)
                if dst.hp>0: dip(dst,src)
            if dst.link[0]>t and not e.busy:                       # 쇠사슬: 묶인 적이 함께 다쳐요
                e.busy=1
                for o in side[dst.side]:
                    if o is not dst and o.hp>0 and o.link[0]>t: wound(src,o,d*dst.link[1])
                e.busy=0
        return d
    def spare(src,dst):                                            # 쓰러질 순간에 버티게 하는 패시브(여포, 화타)
        if not on: return False
        fn=dst.ps.get('brink')
        if fn and fn(e,dst,dst.q,src): return True
        for o,fn in H['save'][dst.side]:
            if (line or o is not dst and o.hp>0) and fn(e,o,o.q,dst,src): return True
        return False
    def dip(u,src):                                                # 체력이 정한 선 아래로 떨어졌는지
        if not alive(1-u.side): return                             # 마지막 적이 쓰러지며 되찌른 상처에는 반응할 상대가 없어요
        fn=u.ps.get('low')
        if fn and not u.lowed and u.hp<u.max*u.q.x/100: u.lowed=1; fn(e,u,u.q,src)
        for o,fn in H['mlow'][u.side]:
            if (line or o is not u) and o.hp>0 and u.hp>0 and u.i not in o.met and u.hp<u.max*o.q.x/100: o.met.add(u.i); fn(e,o,o.q,u,src)
    def wound(src,dst,d):                                          # 배수를 거치지 않는 피해
        if dst.hp<=0 or dst.undy>t: return
        q=min(dst.shield,d); dst.shield-=q; d=min(d-q,dst.hp); dst.hp-=d; S['sigdmg']+=d; put('wnd',src.i,dst.i,num(dst,d))
        if dst.hp<1:
            dst.hp=0
            if not spare(src,dst): fall(src,dst)
        else: dip(dst,src)
    def fall(src,dst):
        S['ko']+=1; S['lf']=dst.side; dst.act=None; dst.goal=None; dst.vx=dst.vy=0; casts[:]=[c for c in casts if c['u'] is not dst]; put('ko',src.i,dst.i)
        rest=alive(dst.side)
        if solo and len(rest)==1:
            r=rest[0]; r.buff=max(r.buff,p['solo']); r.bf_t=999; r.cd=min(r.cd,t+1.2); S['solo']+=1; put('solo',r.i)
        if on:
            fn=src.ps.get('kill')
            if fn and src.hp>0 and src.side!=dst.side: fn(e,src,src.q,dst)
            fn=dst.ps.get('last')
            if fn: fn(e,dst,dst.q,src)
            for o in us:
                fn=o.ps.get('fell')
                if fn and o.hp>0: fn(e,o,o.q,dst,src)
    def stagger(f,T,hard=False):
        if f.firm>t: return False
        if f.act and f.act['k']=='sig' and not hard: return False
        if not hard and t<f.poise: return False
        if f.act and f.act['k'] in('atk','hop'): f.act=None
        f.lock=max(f.lock,t+T*f.kl); f.vx=f.vy=0; f.goal=None; f.combo=0; f.stg=f.stg+1 if t-f.calm0<3 else 1; f.calm0=t
        if f.stg>=2: f.poise=t+2.4; f.stg=0
        if 'held' in f.ps: f.ps['held'](e,f,f.q)
        return True
    for u in us: u.calm0=-9.
    def hop(u,b): u.act=dict(k='hop',end=t+.46); u.lock=t+.46; put('hop',u.i,round(b),int(u.x),int(u.y)); u.x+=b; u.hopt=t; u.cnt=t+u.q.T if u.bait else u.cnt
    def remix(u):
        a=d=v=r=1.
        for k,(end,w,x,y,z) in list(u.bs.items()):
            if end<=t: del u.bs[k]; continue
            a*=w; d*=x; v*=y; r*=z
        u.ka,u.kd,u.ks,u.kr=a,d,v,r
    def buff(u,T,atk=1.,dr=1.,spd=1.,rate=1.,key=None):
        if key is None: u.nbuf+=1; key=u.nbuf
        u.bs[key]=(t+T,atk,dr,spd,rate); remix(u)
    def drop(f,cd):                                                # 하던 동작을 멈춰요. 모으던 기술은 cd초 뒤로 미뤄져요
        if f.act and f.act['k']=='sig': casts[:]=[c for c in casts if c['u'] is not f]; f.cd=t+cd
        f.act=None
    def hold(f,T,hard=0):                                          # 굳히기(고유 기술을 모으는 중이거나 끄떡없는 상태면 듣지 않아요)
        if f.hp<=0 or f.firm>t or not hard and f.act and f.act['k']=='sig': return
        drop(f,2.); f.lock=max(f.lock,t+T*f.kl); f.hd=t+T*f.kl; f.vx=f.vy=0; f.goal=None; f.combo=0
        if 'held' in f.ps: f.ps['held'](e,f,f.q)
    def weak(f,k,T):
        if f.hp>0 and not f.pure: f.weak=min(k,f.weak); f.wk_t=max(f.wk_t,t+T)
    def burn(f,b,T,src):
        if f.hp>0 and not f.pure: f.burn=b*atk(src,src.stat); f.bn_t=t+T
    def shield(a,k,T): a.shield=max(a.shield,a.max*k); a.sh_t=max(a.sh_t,t+T)
    def heal(a,k):
        if a.hp>0:
            h=a.hp; a.hp=min(max(a.max,a.hp),a.hp+a.max*k)
            if a.hp-h>.015*a.max: put('heal',a.i,num(a,a.hp-h))
    def back(f,u):                                                 # 한 걸음 물러서기
        b=70 if f.x>=u.x else -70
        if f.hp>0 and f.undy<=t and not(f.act and f.act['k']=='sig') and F.free(f.x+b,f.y) and F.line(f.x,f.y,f.x+b,f.y): z=f.lock; hop(f,b); f.lock=max(z,f.lock)
    def flee(m,T):
        L=alive(1-m.side)
        if L and not m.act: x,y=refuge(m,L,[a for a in side[m.side] if a.hp>0 and a is not m],320,12); move(m,x,y); m.plan=('retreat',t+T); m.pt=t+.6
    def say(u,*L,end=0,k=0): u.np+=1; S['pas']+=1; put('pas',u.i,[f.i for f in L],int(k),round(end,1))
    def help_(u,m): u.np+=1
    def mark(u,*L):                                                # 늘 붙어 있는 패시브는 4초에 한 번만 알려요
        if t>=u.mt: u.mt=t+4.; say(u,*L)
    on=any(u.ps for u in us); n0=[len(side[0]),len(side[1])]; H={k:[[(u,u.ps[k]) for u in side[s] if k in u.ps] for s in(0,1)] for k in('tatk','tdfn','soak','mlow','save','aim')}
    e=Ctx(); e.t=t; e.F=F; e.rng=rng; e.busy=0; e.wait=[]; e.odd=on and any(u.code in('dengai','lumeng','zhugeliang') and u.ps for u in us); e.D=D; e.A=lambda u:atk(u,u.stat)
    e.foes=lambda u:alive(1-u.side); e.team=lambda u:alive(u.side); e.mates=lambda u:[a for a in side[u.side] if a.hp>0 and a is not u]; e.near=lambda u,r:[f for f in side[1-u.side] if f.hp>0 and f.hide<=t and D(u,f)<r]
    e.lone=line; e.count=lambda s:sum(u.hp>0 for u in side[s])+(line['bench'][s] if line else 0); e.share=lambda u:sum(max(0,m.hp)/m.max for m in side[u.side])/n0[u.side]
    e.buff,e.hold,e.weak,e.burn,e.shield,e.heal,e.back,e.flee,e.say,e.mark,e.drop,e.aid,e.wound=buff,hold,weak,burn,shield,heal,back,flee,say,mark,drop,help_,wound; e.carry=lambda u,m:None; e.go=lambda u,x,y:move(u,x,y); e.later=lambda T,fn:e.wait.append((round(t+T,2),fn)); e.strike2=lambda u,f,k:put('wnd',u.i,f.i,num(f,hurt(u,f,u.m['pw']*pwS*kp[u.m['kind']]*k,u.stat,True)),1); e.full=lambda s:not line['lost'][s] if line else e.count(s)==n0[s]; e.pounce=lambda u:pounce(u)
    def cutoff(f,by):
        c=f.act
        if c and c['k']=='sig' and f.m['kind']!='front':
            f.act=None; casts[:]=[q for q in casts if q['u'] is not f]; f.cd=t+4.; S['cut']+=1; put('cut',f.i,by.i); return True
    def shift(f,dx,dy=0.):          # 밀려남. 물가에서 세게 밀리면 빠졌다가 같은 쪽으로 기어 나와요.
        sway=F.wet and abs(dx)>=p['wet'] and t>2                                            # 세게 밀리면 물에 빠져요. 개전 한 합은 빼요
        if sway and F.name=='chibi': dx*=p['sway']                                          # 흔들리는 배에서는 더 멀리 밀려나요
        n=max(1,int(abs(dx)/12)); x,y=f.x,f.y
        for _ in range(n):
            nx,ny=x+dx/n,y+dy/n
            if not F.free(nx,ny):
                if sway and F.at(clamp(f.x+dx,20,1180),y)=='~' and rng.random()<.8: S['wet']+=1; f.lock=max(f.lock,t+1.9); f.inv=t+1.9; f.wet=t+1.5; put('wet',f.i,int(x),int(y)); h=f.max*.05; f.hp=max(1,f.hp-h)
                break
            x,y=nx,ny
        f.x,f.y=x,y; f.vx=f.vy=0
    # ── 여포의 광폭화: 포효하고, 가까운 적에게 뛰어들어 땅을 내리찍고, 한 바퀴 돌려 벤 다음 싸움을 이어요 ──
    def pounce(u):
        u.act=dict(k='leap'); u.lock=u.nb=t+RAGE['free']; ev_=[]
        def aim(f):                                                # 내려설 자리: 상대 바로 옆(이쪽이 막혔으면 건너편). 물과 벼랑은 뛰어넘어요
            s=1 if f.x>=u.x else -1
            for q in(-s,s):
                x=f.x+q*RAGE['by']
                if F.free(x,f.y) and F.line(x,f.y,f.x,f.y,'~#f'): return x,f.y
            return F.snap(f.x-s*RAGE['by'],f.y)
        def up():
            if not alive(1-u.side): return done()                  # 같은 순간에 마지막 적이 쓰러졌으면 뛰지 않아요
            f=u.tgt=min(alive(1-u.side),key=lambda f:D(u,f)); u.tt=t+3.; n=5; x,y=aim(f); u.f=1 if f.x>=x else -1
            ev_[:]=[round(t,2),'leap',u.i,f.i,int(u.x),int(u.y),int(x),int(y),round(t+.1*n,2),round(t+RAGE['spin']-RAGE['up'],2)]
            if log: ev.append(ev_)
            for k in range(n,0,-1): e.later(.1*(n-k+1),lambda k=k:fly(f,k))
        def fly(f,k):                                              # 떠 있는 동안에도 상대를 따라가요. 한 번에 뛸 수 있는 거리는 정해져 있어요
            x,y=aim(f) if f.hp>0 else (u.x,u.y); q=min(1.,RAGE['far']/5/max(1.,hypot(x-u.x,(y-u.y)*K)/k)); x,y=u.x+(x-u.x)*q/k,u.y+(y-u.y)*q/k
            if k==1:
                u.x,u.y=(x,y) if F.free(x,y) else F.snap(x,y)
                if f.hp>0: u.f=1 if f.x>=u.x else -1
                ev_[6:8]=int(u.x),int(u.y); crash(0,u.x+62*u.f,u.y); e.later(RAGE['spin']-RAGE['up']-.5,lambda:crash(1,u.x,u.y)); e.later(RAGE['free']-RAGE['up']-.5,done)
            else: u.x,u.y=x,y
        def crash(k,x,y):
            r,pw,T,push=RAGE['hit'][k]; G=[]
            for f in alive(1-u.side):
                if f.hp<=0 or f.inv>t or hypot(f.x-x,(f.y-y)*K)>r or not F.reach(u,f): continue
                X,Y=int(f.x),int(f.y); d=num(f,hurt(u,f,u.m['pw']*pwS*kp['front']*pw,u.stat,True)); ok=0
                if f.hp>0:
                    cutoff(f,u); ok=not(f.act and f.act['k']=='sig') and stagger(f,T,True)
                    if ok: shift(f,push*(1 if f.x>=u.x else -1))
                G.append([f.i,d,int(ok or f.hp<=0),X,Y])
            put('crash',u.i,k,G,int(x),int(y))
        def done():
            if u.act and u.act['k']=='leap': u.act=None
        e.later(RAGE['up'],up)
    # ── 피하기: 뒤로 뛰거나, 위아래로 비켜서거나, 숙여요 ──
    def dodge(f,u,low=False):
        d=1 if f.x>=u.x else -1; o=[]
        if F.ok(f.x,f.y,f.x+d*64,f.y): o+=['back']*2
        for s in(-1,1):
            if F.ok(f.x,f.y,f.x+d*10,f.y+s*34): o.append('up' if s<0 else 'down')
        if low: o+=['duck']*3
        k=rng.choice(o or['duck']); f.goal=None; f.act=dict(k='dodge',end=t+.42); f.lock=t+.42; f.inv=t+.36; f.dg=t+2.6; f.f=-d; f.vx=f.vy=0; put('dodge',f.i,k,int(f.x),int(f.y),u.i)
        if k=='back': f.x+=d*64
        if k in('up','down'): f.x+=d*10; f.y+=-34 if k=='up' else 34
        f.cnt=t+1.5; f.nb=min(f.nb,t+.42); f.hopt=t; S['dodge']+=1
        if 'ev' in f.ps: f.ps['ev'](e,f,f.q,u)
    # ── 자리 고르기: 적에게서 멀고, 동료 곁이고, 바위 뒤나 높은 곳이면 좋은 자리예요 ──
    def refuge(u,foes,mates,far,n=9):
        best=(-1e9,u.x,u.y); a0=rng.uniform(0,6.28)
        for j in range(n):
            a=a0+j*6.283/n; r=far*(.6+.4*rng.random()); x,y=u.x+cos(a)*r,u.y+sin(a)*r/K
            if not F.free(x,y): x,y=F.snap(x,y)
            nr=min(hypot(f.x-x,(f.y-y)*K) for f in foes); mx,my=(u.x+x)/2,(u.y+y)/2; md=min(hypot(f.x-mx,(f.y-my)*K) for f in foes); s=min(nr,430)+.7*min(md,170)-max(0,abs(x-600)-330)*.45-max(0,abs(y-440)-130)*.4
            for m in mates:
                q=hypot(m.x-x,(m.y-y)*K)
                if q<190: s+=60 if q>60 else -40
            c=F.at(x,y); s+=55 if c=='h' else 35 if c=='w' else -90 if c=='s' else 0
            if not F.line(u.x,u.y,x,y): s-=80                                                # 돌아가야 하는 길은 멀어요
            if any(f.far and not F.sight(f.x,f.y,x,y) for f in foes): s+=60
            for z in fires:
                if hypot(z[0]-x,(z[1]-y)*K)<z[2]+30: s-=300
            if s>best[0]: best=(s,x,y)
        return best[1],best[2]
    def move(u,x,y,mode='run'):
        if not F.free(x,y): x,y=F.snap(x,y)
        u.goal=(x,y); u.mode=mode; u.wp=None
    def steer(u):
        tx=ty=0.
        if u.goal:
            gx,gy=u.goal
            if u.wp is None or t>=u.wt: u.wp=F.way(u.x,u.y,gx,gy); u.wt=t+.3
            wx,wy,dist=u.wp; dx,dy=wx-u.x,(wy-u.y)*K; d=hypot(dx,dy); final=wx==gx and wy==gy
            if d<5 and final: u.goal=None
            elif d<14 and not final: u.wp=None
            else:
                top=u.spd*u.ks*(1. if u.mode=='run' else .46 if u.mode=='walk' else .42)*GO.get(F.at(u.x,u.y),1.)*(p['held'] if u.pin>t else 1.); v=min(top,sqrt(2*760*d)) if final else top; tx,ty=dx/d*v,dy/d*v
        for o in us:
            if o is u or o.hp<=0: continue
            ex,ey=u.x-o.x,(u.y-o.y)*K; w=56. if o is u.tgt else 165. if o.act and o.act['k']=='sig' else p['room']
            if -w<ex<w and -w<ey<w:
                q=hypot(ex,ey) or 1.
                if q<w: k=(w-q)*2.4/q; tx+=ex*k; ty+=ey*k*1.25
        ax,ay=tx-u.vx,ty-u.vy; a=hypot(ax,ay); m=ACC*DT
        if a>m: ax*=m/a; ay*=m/a
        u.vx+=ax; u.vy+=ay; nx,ny=u.x+u.vx*DT,u.y+u.vy*DT/K
        if F.ok(u.x,u.y,nx,ny): u.x,u.y=nx,ny
        elif F.free(nx,u.y): u.x=nx; u.vy=0.; u.wp=None
        elif F.free(u.x,ny): u.y=ny; u.vx=0.; u.wp=None
        else: u.vx=u.vy=0.; u.wp=None
        if on: v=hypot(u.vx,u.vy); u.run=u.run+v*DT if u.mode=='run' and v>120 else u.run*.8
    def face(u,tg):
        v=hypot(u.vx,u.vy); want=u.f
        if u.mode=='run' and u.goal and v>100 and abs(u.vx)>60: want=1 if u.vx>0 else -1
        elif tg and abs(tg.x-u.x)>14: want=1 if tg.x>u.x else -1
        if want!=u.f and t>=u.ft: u.f=want; u.ft=t+.4
    # ── 누구를 노릴지 ──
    def target(u,foes,mates):
        if u.tgt and u.tgt.hp>0 and t<u.tt and u.tgt in foes: return u.tgt
        st=stance[u.side]; best=None
        if war_ and u.typ==0:                                      # 방패병이 붙어 막으면 그 방패병부터 뚫어야 해요
            b=next((f for f in foes if f.mark is u and D(u,f)<p['pin'] and F.reach(u,f)),None)
            if b: u.tgt=b; u.tt=t+.3; return b
        for f in foes:
            s=(D(u,f) if not war_ else D(u,f)*.7+ORD[u.typ][f.typ])-130*(1-f.hp/f.max)+p['crowd']*sum(m.tgt is f and not m.far for m in mates)*(len(foes)>1)
            if f is u.tgt: s-=70
            if st==1 and f.far: s-=p['hunt']
            if st==2 and any(a.far and D(a,f)<200 for a in mates): s-=120
            if f.plan and f.plan[0]=='retreat': s+=110*(1-u.bold)
            if u.far: s=s*.6+60*f.far
            if 'pref' in u.ps: s+=u.ps['pref'](e,u,u.q,f)
            if best is None or s<best[0]: best=(s,f)
        u.tgt=best[1]; u.tt=t+rng.uniform(1.4,2.4); return u.tgt
    for u in us: u.tt=0.
    # ── 기본 공격 ──
    def strike(u,tg,i,rush=False,turn=False):
        if on:
            fn=tg.ps.get('charm')
            if fn and u.chm<=t and fn(e,tg,tg.q,u): u.nb=t+.25; u.goal=None; return
            u.hide=0.; u.ran=u.run>u.dash; u.run=0.
        m=u.mv[i]; r=u.kr; u.f=1 if tg.x>u.x else -1; far=u.far and not(u.near and i==1); fly=max(.06,(hypot(tg.x-u.x,(tg.y-u.y)*K)-50)/560) if far else 0.
        u.act=dict(k='atk',t0=t,hit=t+m['hit']/r+fly,free=t+m['free']/r,i=i,tg=tg,rush=rush,turn=turn,far=far,seen=False,done=False,cnt=t<u.cnt,m=m); u.goal=None; u.vx=u.vy=0; u.cnt=0.; u.lock=t+m['free']/r; S['basic']+=1; u.calm=t; put('atk',u.i,tg.i,i,round(t+m['hit']/r+fly,2),int(rush)+2*int(turn),int(u.x),int(u.y),*([round(r,2)] if r!=1 else []))
    def land(u,a):
        f=a['tg']; m=a['m']
        if f.hp<=0: return
        if not a['far']:
            gap=(f.x-u.x)*u.f; want=m['R']
            if -60<gap<0: u.f=-u.f; gap=-gap                                              # 등 뒤로 빠져나간 상대는 돌아서며 쳐요
            step=clamp(gap-want-20,0,150 if u.undy>t else 70)                              # 휘두르는 사이 멀어진 만큼 한 걸음 더 내디뎌요
            if step and not F.ok(u.x,u.y,u.x+step*u.f,u.y): step=0
            if not(0<=gap-step<want+62) or abs(f.y-u.y)*K>100 or f.inv>t:
                if f.inv<=t: S['miss']+=1; put('miss',u.i,f.i)
                return
            u.x+=step*u.f
            u.y+=clamp(f.y-u.y,-30,30) if F.ok(u.x,u.y,u.x,u.y+clamp(f.y-u.y,-30,30)) else 0
        elif f.inv>t or not F.sight(u.x,u.y,f.x,f.y): put('miss',u.i,f.i); S['miss']+=1; return
        how=0; k=1.
        if a.get('parry'):
            how=1; k=.45; S['parry']+=1
            if 'parry' in f.ps: f.ps['parry'](e,f,f.q,u)
        elif a['cnt']: how=2; k=1.3*u.cntk; S['punish']+=1
        if a['rush']: how=3; k=1.25
        if a['turn']: how=4; k=1.35
        if stance[u.side]==1 and f.far: k*=p['snag']                                      # 교란: 책사와 궁수를 괴롭혀요
        if how!=1 and f.plan and f.plan[0]=='retreat': k*=1.1
        elif not a['far'] and any(o is not u and o.hp>0 and o.tgt is f and (o.x-f.x)*(u.x-f.x)<0 and D(o,f)<150 for o in side[u.side]): k*=p['flank']; S['flank']+=1; a['fl']=1
        X,Y=int(f.x),int(f.y); ev_=[round(t,2),'hit',u.i,f.i,0,how,a.get('fl',0),0,X,Y,*([] if a['far'] or step<1 else [round(step)])]
        if log: ev.append(ev_)
        d=hurt(u,f,pwB,u.basic,False,k*(.9 if a['far'] else 1),a['far']); ev_[4]=num(f,d)
        if f.hp<=0: return
        if a['rush']:
            if f.firm<=t: ev_[7]=1; cutoff(f,u); stagger(f,.7,True); shift(f,u.f*34)
        elif how!=1:
            if not(a['far'] and f.act and f.act['k']=='atk' and not f.far) and stagger(f,.46): ev_[7]=1; shift(f,u.f*(46 if u.rig=='zhugeliang' and a['i']==1 else u.shove))
        else: f.lock=max(f.lock,t+.3); f.cnt=t+.9; f.nb=min(f.nb,t+.35)
    # ── 고유 기술 ──
    def inside(u,m,f,x,y,d):                  # 닿는 모양 안에 있는지
        s=m['shape']; dx,dy=(f.x-u.x)*d,abs(f.y-u.y)*K
        if s=='arc': return -20<dx<m['a'] and dy<m['b']+max(0,dx)*.12
        if s=='ring': return hypot(f.x-(u.x+88*d),dy)<m['a']*.72
        if s=='line': return -10<dx<m['a'] and dy<m['b']
        if s=='lane': return 20<dx<m['a'] and dy<m['b']
        if s=='cone': return -20<dx<m['a'] and dy<40+max(0,dx)*.8 and hypot(dx,dy)<m['a']
        if s=='spot': return hypot(f.x-x,(f.y-y)*K)<m['a']
        return False
    def cast(u,tg,x,y,end=None,clash=None):
        m=u.m; end=end or t+m['cast']*rng.uniform(1.,1.02); u.f=1 if x>u.x else -1; c=dict(u=u,m=m,t0=t,end=end,tg=tg,x=x,y=y,d=u.f,seen={u.i},clash=clash); u.act=dict(k='sig',c=c); u.lock=end; u.goal=None; u.vx=u.vy=0; casts.append(c); u.calm=t; u.hide=0.
        for o,fn in H['aim'][1-u.side]:
            if o.hp>0: fn(e,o,o.q,c)
        put('cast',u.i,tg.i if tg else -1,round(end,2),round(x),round(y),int(u.x),int(u.y)); return c
    def heed(u,foes):                          # 적의 고유 기술을 알아차리고 어떻게 할지 정해요
        for c in casts:
            w=c['u']
            if w.side==u.side or u.i in c['seen'] or t<c['t0']+.5-.25*u.wit: continue
            c['seen'].add(u.i); m=c['m']; left=c['end']-t; k=m['kind']; me=stance[u.side]
            if k!='front' and not u.far and left>.55 and rng.random()<(.34+.16*u.bold+(.15 if me==1 else 0))*p['cut']:
                need=max(0,D(u,w)-u.R-40)/u.spd+.25+u.mv[0]['hit']
                if need<left-.05: u.rush=w; u.tgt=w; u.tt=c['end']; u.plan=('rush',c['end']); put('say',u.i,'rush'); return True
            if k=='aid' or u.undy>t: continue                                              # 불사인 동안에는 피하지 않고 맞서요
            if not smart[u.side]: continue
            if k=='front':
                if c['tg'] is u and c['clash'] is None and u.m['kind']=='front' and u.cd<=t+p['meet'] and S['clash']<4 and 60<D(u,w)<330 and rng.random()<(.5+(.18 if me==2 else 0))*counter[u.side]*p['clash'] and F.line(u.x,u.y,w.x,w.y):
                    end=max(c['end'],t+min(u.m['cast'],1.3)); c['end']=w.lock=end; q=cast(u,w,w.x,w.y,end,c); c['clash']=q; w.act['c']=c; put('counter',u.i,w.i); return True
                if c['tg'] is not u and not u.far and (c['tg'].far or c['tg'].hp<.55*c['tg'].max) and D(u,c['tg'])<270 and rng.random()<(.55+(.25 if me==2 else 0))*p['guard']:   # 동료 앞을 막아서요
                    f=c['tg']; x,y=f.x-c['d']*52,f.y
                    if hypot(x-u.x,(y-u.y)*K)/u.spd<left-.1 and F.free(x,y): move(u,x,y); u.plan=('guard',c['end']+.1); c['by']=u; S['block']+=1; put('say',u.i,'guard'); return True
                continue
            if inside(w,m,u,c['x'],c['y'],c['d']) and rng.random()<(.34+.42*u.wit)*p['read']:        # 범위 밖으로 나가요
                best=None
                for j in range(12):
                    a=j*.5236
                    for r in(90,150,215):
                        x,y=u.x+cos(a)*r,u.y+sin(a)*r/K
                        if r/u.spd+.12>left or not F.free(x,y): continue
                        o=u.x,u.y; u.x,u.y=x,y; bad=inside(w,m,u,c['x'],c['y'],c['d']); u.x,u.y=o
                        if bad: continue
                        s=r+(60 if any(hypot(f.x-x,(f.y-y)*K)<110 for f in foes) else 0)
                        if best is None or s<best[0]: best=(s,x,y)
                if best and F.line(u.x,u.y,best[1],best[2]): move(u,best[1],best[2]); u.plan=('evade',c['end']+.15); put('say',u.i,'evade'); return True
        return False
    def impact(c):
        nonlocal last
        u,m,tg=c['u'],c['m'],c['tg']; casts.remove(c); u.act=None; last=t; S['sig']+=1; u.cd=t+p['cd']*u.cdk*(.8 if u.bf_t>900 else 1)*rng.uniform(.95,1.05); u.lock=t+m['tail']; u.nb=max(u.nb,u.lock+.1); foes=alive(1-u.side); mates=alive(u.side); st=u.stat; hits=[]; k=pwS*kp[m['kind']]*(W['aid'] if war_ and m['kind']=='aid' else 1)*c.get('k',1.); d=c['d']; by=c.get('by')
        if m['kind']=='aid':
            o=sorted(mates,key=lambda a:a.hp/a.max)[:m['n']]
            G=[]
            for a in o:
                q=(.62+st/240.)*aidx*u.sp*(W['aid'] if war_ else 1); h0=a.hp
                if 'shield' in m: a.shield=max(a.shield,a.max*m['shield']*q); a.sh_t=t+6
                if 'heal' in m: a.hp=min(max(a.max,a.hp),a.hp+a.max*m['heal']*q)
                if 'buff' in m and a.bf_t<900: a.buff=m['buff']; a.bf_t=t+5
                G.append([a.i,num(a,a.hp-h0)])
            put('aid',u.i,G); foes=[f for f in foes if f is tg] or foes[:1]
            for f in foes: hits.append([f.i,num(f,hurt(u,f,m['pw']*k,st,True)),0,int(f.x),int(f.y)])
        else:
            if m['kind']=='front' and m['shape'] in('arc','ring','line') and tg and tg.hp>0:    # 마지막 순간까지 겨누고 내디뎌요
                q=tg
                if by and by.hp>0 and abs(by.y-tg.y)*K<60 and D(by,tg)<120: q=by; put('say',by.i,'block')
                dy=clamp(q.y-u.y,-34,34)
                if F.ok(u.x,u.y,u.x,u.y+dy): u.y+=dy
                over=(q.x-u.x)*d-m['go']; u.x+=0
                if over>0 and over<90: c['ext']=over
            def boon(f):                       # 화상·약화·늦추기
                if 'burn' in m and not f.pure: f.burn=m['burn']*atk(u,st)*(1.25 if F.fuel else 1); f.bn_t=t+(5.5 if F.fuel else 3.5)
                if 'weak' in m and not f.pure: f.weak=m['weak']; f.wk_t=t+4
                if 'delay' in m: f.cd=max(f.cd,t)+m['delay']
            ext=c.get('ext',0); X=u.x; u.x+=ext*d; L=[]
            for f in foes:
                if m['shape']=='one': ok=f is tg and F.sight(u.x,u.y,f.x,f.y)
                else: ok=inside(u,m,f,c['x'],c['y'],d) and (m['shape'] in('arc','ring') or F.sight(X,u.y,f.x,f.y)) and (m['kind']!='front' or 'far' in m or u.mk in('wave','daggers') or F.reach(u,f))
                if ok: L.append(f)
            u.x=X; L.sort(key=lambda f:(f is not tg,abs(f.x-c['x'])+abs(f.y-c['y']))); S['sigaim']+=1; n=0
            if by in L and tg in L: L.remove(tg)
            for f in L:
                if f.inv>t or c.get('dodged',{}).get(f.i): hits.append([f.i,0,1,int(f.x),int(f.y)]); continue
                q=1. if n==0 else p['part'] if m['kind']=='front' else .85; n+=1; f.goal=None
                X,Y=int(f.x),int(f.y); hits.append([f.i,num(f,hurt(u,f,m['pw']*k,st,True,q*(.85 if f is by else 1),m['shape'] in('spot','lane','one'))),0,X,Y])
                if f.hp<=0 or f.firm>t: 
                    if f.hp>0: hits[-1].append(0); boon(f)
                    continue
                if m['kind']=='front' or 'stun' in m or m['shape']=='spot': cutoff(f,u)
                if f.act and f.act['k']=='sig' and f.act['c'] in casts and m['kind']=='front' and f.m['kind']=='front': hits[-1].append(0)
                else: f.act=None if not(f.act and f.act['k']=='sig') else f.act; f.lock=max(f.lock,t+(.62 if m['push']<90 else .8)*f.kl); f.plan=None; f.vx=f.vy=0; f.combo=0
                if m['push'] and not(f.act): shift(f,(d if m['shape']!='spot' else (1 if f.x>=u.x else -1))*m['push'])
                if 'stun' in m: f.lock=max(f.lock,t+m['stun']*f.kl+.3*f.kl)
                if 'held' in f.ps: f.ps['held'](e,f,f.q)
                boon(f)
            S['sighit']+=n>0
            if u.mk=='fire' and F.fuel: fires.append((u.x+d*180,u.y,120,t+4.5,u)); put('blaze',round(u.x+d*180),round(u.y),round(t+4.5,1))
            if m['dx']:
                q=m['dx']
                while q>0 and not(F.free(u.x+q*d,u.y) and F.line(u.x,u.y,u.x+q*d,u.y)): q-=15
                u.x+=max(0,q)*d
        put('sig',u.i,tg.i if tg else -1,hits,round(c['x']),round(c['y'])); u.sigt=t
        if on:
            u.big=1.; fn=u.ps.get('used'); L=[us[h[0]] for h in hits if not h[2] and us[h[0]].hp>0]
            if fn and u.hp>0: fn(e,u,u.q,L)
            for o in us:
                fn=o.ps.get('sig')
                if fn and o is not u and o.hp>0: fn(e,o,o.q,u,sum(not h[2] for h in hits))
    def duel(c,q):                             # 격돌: 두 기술이 맞부딪쳐요
        nonlocal last
        u,v=c['u'],q['u']; mx,my=(u.x+v.x)/2,(u.y+v.y)/2; d=1 if v.x>=u.x else -1
        if not F.line(u.x,u.y,v.x,v.y): c['clash']=None; return impact(c)                   # 사이가 막혀 있으면 맞부딪칠 수 없어요
        S['clash']+=1
        if not F.free(mx,my): mx,my=F.snap(mx,my)
        for w,s in((u,-d),(v,d)): w.x,w.y=F.slide(mx,my,s*48),my; w.f=-s
        pa=u.m['pw']*(1+.2*(u.mk in('multi','thrust','wave')))*atk(u,u.stat)*rng.uniform(.92,1.08); pb=v.m['pw']*(1+.2*(v.mk in('multi','thrust','wave')))*atk(v,v.stat)*rng.uniform(.92,1.08); r=pa/pb; casts.remove(q); v.act=None
        if .95<r<1.053:
            casts.remove(c); u.act=None; S['draw']+=1; S['sig']+=2; last=t+.4; put('clash',u.i,v.i,-1,int(mx),int(my),d)
            for w,s in((u,-1),(v,1)): w.cd=t+p['cd']*.7; w.lock=t+1.1; w.nb=t+1.3; shift(w,s*d*34)
        else:
            if r<1: casts.remove(c); casts.append(q); u.act=None; u,v,c=v,u,q
            S['sig']+=1; v.cd=t+p['cd']; put('clash',c['u'].i,v.i,u.i,int(mx),int(my),u.f); c['k']=.8*c.get('k',1.); c['tg']=v; c['d']=u.f; c['x'],c['y']=v.x,v.y; c['clash']=None; v.inv=0; impact(c); v.lock=max(v.lock,t+1.1); last=t+.4
    # ── 고유 기술을 쓸 때를 노려요 ──
    def plan_sig(u,tg,foes,mates):
        m=u.m; k=m['kind']; ripe=t-u.cd
        if t+m['cast']<last+p['spot'] or any(abs(c['end']-(t+m['cast']))<p['spot'] for c in casts): return False
        if k=='aid':
            if 'heal' in m and 'buff' not in m and min(a.hp/a.max for a in [u,*mates])>.8 and ripe<4: return False
            cast(u,tg,tg.x,tg.y); return True
        if k=='front' and not m.get('far'):
            opts=sorted(foes,key=lambda f:D(u,f)-60*(f.lock>t+.6)-90*(f is tg)+140*(f.hp<=0)); f=opts[0]; dx=abs(f.x-u.x); dy=abs(f.y-u.y)*K
            lo,hi=m['go']-75,m['go']+82
            if lo<=dx<=hi and dy<46 and F.line(u.x,u.y,u.x+(1 if f.x>u.x else -1)*max(40,dx-60),u.y): cast(u,f,f.x,f.y); return True
            if D(u,f)<420:                    # 쓰기 좋은 거리로 자리를 옮겨요
                s=1 if u.x>=f.x else -1; x=f.x+s*(m['go']+10)
                if not F.free(x,f.y): x=f.x-s*(m['go']+10)
                if F.free(x,f.y): move(u,x,f.y,'run' if hypot(x-u.x,(f.y-u.y)*K)>70 else 'walk'); u.pt=t+.3; return True
            return False
        best=None
        for f in foes:                         # 설치·교란: 한 번에 가장 많이 묶이는 곳을 골라요
            d=1 if f.x>u.x else -1
            if m['shape'] in('spot','one'):
                if D(u,f)>520 or not F.sight(u.x,u.y,f.x,f.y): continue
                n=sum(inside(u,m,o,f.x,f.y,d) for o in foes) if m['shape']=='spot' else 1; x,y=f.x,f.y
            else:
                n=sum(inside(u,m,o,0,0,d) for o in foes); x,y=u.x+d*m['a']*.6,u.y
                if not n: continue
            s=n+.35*sum(o.lock>t+.5 and D(o,f)<130 for o in foes)+.2*(f is tg)+.3*(1-f.hp/f.max)
            if best is None or s>best[0]: best=(s,f,x,y,n)
        need=min(2,len(foes)) if ripe<2.2 else 1
        if best and best[4]>=need:
            near=min((D(u,f) for f in foes if not f.far),default=999)
            if near>95 or ripe>2.5 or u.mk=='roar': cast(u,best[1],best[2],best[3]); return True
        if ripe>1 and m['shape'] in('lane','cone') and t>=u.pt:
            f=min(foes,key=lambda f:D(u,f)); s=1 if u.x>=f.x else -1; r=(170 if m['shape']=='lane' else 120); x,y=F.snap(f.x+s*r,f.y); move(u,x,y,'run'); u.pt=t+.5; return True
        return False
    # ── 다음 행동 ──
    def think(u):
        foes=alive(1-u.side); mates=[a for a in side[u.side] if a.hp>0 and a is not u]
        if not foes: return
        al=foes; fd=None
        if on:
            if u.chm>t and mates:                                              # 미인계: 잠깐 자기 편을 쳐요
                tg=min(mates,key=lambda m:D(u,m)); u.tgt=tg; u.tt=t+.2; u.plan=None
                if u.far: return strike(u,tg,0) if t>=u.nb and F.sight(u.x,u.y,tg.x,tg.y) else None
                return assault(u,tg,False,(),0)
            if e.odd:
                foes=[f for f in al if f.hide<=t and not(u.awe>t and f is u.awer)]
                if u.awe>t and D(u,u.awer)<240 and u.goal is None: x,y=refuge(u,al,mates,190); move(u,x,y,'walk'); return
                if not foes:
                    if u.goal is None and t>=u.pt: x,y=refuge(u,al,mates,170); move(u,x,y,'walk'); u.pt=t+.8
                    return
            fd=next((f for f in al if f.undy>t),None)                          # 광폭화한 여포: 영리하면 물러나 버티고, 맹장은 맞서요
            if fd and u.undy<=t and not u.brave and (fd.i not in u.fear) and D(u,fd)<330 and not u.act:
                u.fear.add(fd.i)
                if smart[u.side] and rng.random()<.25+.5*u.wit-.2*u.bold: x,y=refuge(u,al,mates,330,12); move(u,x,y); u.plan=('kite',t+2.4); return
        if heed(u,al): return
        me=stance[u.side]; sm=smart[u.side]; tg=target(u,foes,mates); near=min(foes,key=lambda f:D(u,f) if not f.far else D(u,f)+90); nd=D(u,near)
        if fires:
            for z in fires:
                if hypot(z[0]-u.x,(z[1]-u.y)*K)<z[2] and not(u.plan and u.plan[0]=='evade') and sm: x,y=refuge(u,foes,mates,170); move(u,x,y); u.plan=('evade',t+.7); return
        pl=u.plan
        if pl:
            k,until=pl[0],pl[1]
            if t>=until or (k=='rush' and (u.rush is None or u.rush.act is None)): u.plan=None; u.rush=None
            elif k=='rush': return assault(u,u.rush,True)
            elif k in('evade','guard'): return
            elif k=='retreat':
                if nd<u.R+34 and t>u.nb-.2 and not u.far and F.reach(u,near) and rng.random()<(.5 if u.code=='guanyu' else .16):   # 쫓아온 적을 돌아서 베기
                    u.plan=None; put('say',u.i,'turn'); return strike(u,near,1,turn=True) if abs(near.y-u.y)*K<40 else None
                if u.goal is None: u.plan=('breathe',t+2.6); put('say',u.i,'breathe'); return
                if nd<130 and t>u.pt: x,y=refuge(u,foes,mates,260); move(u,x,y); u.pt=t+.6
                return
            elif k=='breathe':
                if nd<185 or t>=u.cd: u.plan=None
                else: return
            elif k=='kite':
                if u.goal is not None: return
                u.plan=None
        if sm and u.hp<.38*u.max and nd<190 and t>=u.rt and mates and u.cd>t+1 and not u.brave:
            u.rt=t+8
            if rng.random()<(.72-.35*u.bold+(.15 if me==2 else -.2 if me==0 else 0))*p['retreat']:
                x,y=refuge(u,foes,mates,330,12); move(u,x,y); u.plan=('retreat',t+2.8); u.pt=t+.6; S['back']+=1; put('say',u.i,'retreat')
                h=min((a for a in mates if not a.far and not a.act),key=lambda a:D(a,near),default=None)      # 가까운 동료가 뒤를 막아 줘요
                if h and D(h,near)<330 and rng.random()<.7*p['guard']: h.tgt=near; h.tt=t+2.6; S['cover']+=1; put('say',h.i,'cover')
                return
        if u.undy>t: tg=u.tgt=near; u.tt=t+.3                                 # 불사인 동안에는 가장 가까운 적만 쉬지 않고 몰아쳐요
        elif t>=u.cd and plan_sig(u,tg,foes,mates): return
        if u.far: return shooter(u,tg,near,nd,foes,mates,sm)
        if war_ and sm and u.typ==1:
            w=ward(u,foes,mates)
            if w: return bar(u,tg,near,foes,mates,w)
        if sm and t>=u.nb-.3 and tg is not near:                            # 책사가 물리면 먼저 달려가 떼어 놓아요
            for a in mates:
                if a.far:
                    f=min(foes,key=lambda f:D(a,f))
                    if not f.far and D(a,f)<160 and f is not tg and D(u,f)<430 and rng.random()<(.5 if me==2 else .3)*p['guard']: u.tgt=tg=f; u.tt=t+2; S['cover']+=1; put('say',u.i,'cover'); break
        if t>=u.nb and D(u,tg)>u.R+62:                                        # 노리던 적이 멀면, 지나는 길에 걸린 적부터 쳐요
            b=min((f for f in foes if f is not tg and abs(f.y-u.y)*K<=36 and 30<abs(f.x-u.x)<u.R+46 and F.reach(u,f)),key=lambda f:D(u,f),default=None)
            if b: return strike(u,b,0)
        assault(u,tg,False,mates,sm)
    def assault(u,tg,rush=False,mates=(),sm=1):
        i=u.combo%2 if u.combo else int(rng.random()<.5); R=u.mv[i]['R']; ready=rush or t>=u.nb
        if ready:
            if t>=u.side_t or not u.sd or u.sdt is not tg:                             # 어느 쪽에서 칠지: 동료가 이미 붙은 쪽의 반대편
                s=1 if u.x>=tg.x else -1; u.sdt=tg; u.side_t=t+1.6
                if u.rear and F.ok(tg.x,tg.y,tg.x-tg.f*R,tg.y): s=-tg.f                       # 등 뒤를 노려요
                elif sm and not rush and any(a.tgt is tg and D(a,tg)<170 and (a.x-tg.x)*s>0 for a in mates) and F.ok(tg.x,tg.y,tg.x-s*R,tg.y): s=-s
                elif not F.ok(tg.x,tg.y,tg.x+s*R*.9,tg.y) and F.ok(tg.x,tg.y,tg.x-s*R*.9,tg.y): s=-s
                u.sd=s
            s=u.sd; gx,gy=tg.x+s*R,tg.y; ox=(u.x-tg.x)*s
            if ox>30 and abs(u.x-gx)<=46 and abs(u.y-gy)*K<=36 and F.reach(u,tg): return strike(u,tg,i,rush)
            if ox<30: gy=tg.y+(1 if u.y>=tg.y else -1)*62; gx=tg.x+s*30
            else: gx+=clamp(tg.vx*.25,-50,50); gy+=clamp(tg.vy*.25/K,-26,26)
            if war_ and sm and u.typ==0 and tg.typ==2 and D(u,tg)>190:
                dx,dy=tg.x-u.x,(tg.y-u.y)*K; L=hypot(dx,dy)
                for f in us:
                    if f.side!=u.side and f.hp>0 and f.typ==1:
                        a=((f.x-u.x)*dx+(f.y-u.y)*K*dy)/L; b=((f.x-u.x)*dy-(f.y-u.y)*K*dx)/L
                        if 20<a<L-40 and abs(b)<105:
                            q=1 if b>0 else -1; X,Y=u.x+dx/L*a-dy/L*q*125,u.y+(dy/L*a+dx/L*q*125)/K
                            if F.free(X,Y): gx,gy=X,Y; break
            if not F.ok(tg.x,tg.y,gx,gy): gx,gy=F.slide(tg.x,tg.y,gx-tg.x),tg.y                 # 벽 너머가 아니라 상대가 선 쪽으로 가요
            d=hypot(gx-u.x,(gy-u.y)*K); move(u,gx,gy,'run' if d>64 or rush else 'walk'); return
        if t>=u.pt or u.goal is None and t>=u.pt-.35:                                  # 칠 때가 아니면 간격을 두고 옆으로 돌며 틈을 봐요
            s=1 if u.x>=tg.x else -1; best=None
            for j in range(6 if sm else 1):
                r=R+(rng.uniform(0,40) if tg.far else rng.uniform(50,135)); x=tg.x+s*r; y=tg.y+rng.uniform(-78,78)
                if not F.ok(tg.x,tg.y,x,y): continue
                c=F.at(x,y); q=rng.random()*40+(60 if c=='h' else 15 if c=='w' else -60 if c=='s' else 0)-sum(max(0,210-hypot(f.x-x,(f.y-y)*K)) for f in us if f.hp>0 and f is not tg and f is not u)*.7
                if best is None or q>best[0]: best=(q,x,y)
            if best: d=(best[1]-u.x)*s; move(u,best[1],best[2],'back' if d>12 else 'walk')
            u.pt=t+rng.uniform(.6,1.05)
    def ward(u,foes,mates):                    # 방패병: 우리 궁병에게 가장 가까운 창병을 맡아, 오는 길목을 막아서요
        A=[m for m in mates if m.typ==2]; T=[f for f in foes if f.typ==0 and not any(m.typ==1 and m.mark is f and D(m,f)<D(u,f) for m in mates)]
        if not A or not T: u.mark=None; return
        d,_,f,m=min(((F.way(m.x,m.y,f.x,f.y)[2],k,f,m) for k,(f,m) in enumerate((f,m) for f in T for m in A)),key=lambda z:z[:2])
        if d>620: u.mark=None; return
        u.mark=f; return f,m,d
    def bar(u,tg,near,foes,mates,w):
        f,m,d=w; e=D(u,f); mine=F.way(u.x,u.y,f.x,f.y)[2]
        if e<p['pin'] and F.reach(u,f):
            f.pin=t+.35; u.tgt=f; u.tt=t+.4
            if t>u.told: u.told=t+5; put('say',u.i,'mark',f.i)
            return assault(u,f,False,mates)
        if d<430 and mine<d+60: u.tgt=f; u.tt=t+.4; return assault(u,f,False,mates)                # 가까이 왔으면 먼저 나가 부딪쳐요
        wx,wy,_=F.way(m.x,m.y,f.x,f.y); L=hypot(wx-m.x,(wy-m.y)*K) or 1.; r=min(L,190.) if (wx,wy)!=(f.x,f.y) else clamp(d*.42,80.,190.); x,y=m.x+(wx-m.x)*r/L,m.y+(wy-m.y)*r/L
        if D(u,near)<u.R+60 and t>=u.nb and F.reach(u,near): u.tgt=near; u.tt=t+.4; return assault(u,near,False,mates)
        if t>=u.pt or u.goal is None:
            u.pt=t+.4
            if hypot(x-u.x,(y-u.y)*K)>26: move(u,x,y,'run' if hypot(x-u.x,(y-u.y)*K)>90 else 'walk')
    def stand(u,tg,foes,mates,far=0):          # 궁병이 설 자리: 높은 곳, 숲, 돌아와야 하는 물·목책 너머, 우리 방패병 뒤
        M=[f for f in foes if not f.far] or foes; G=[m for m in mates if m.typ==1]; C=[(u.x,u.y)]; a0=rng.uniform(0,6.28); L=[]
        for j in range(9): a=a0+j*.698; r=((60,120,190),(150,230,310))[far][j%3]*rng.uniform(.8,1.2); C.append((u.x+cos(a)*r,u.y+sin(a)*r/K))
        for x,y in C+[q for q in F.perch if hypot(q[0]-u.x,(q[1]-u.y)*K)<340]:
            if not F.free(x,y): continue
            c=F.at(x,y); d=hypot(tg.x-x,(tg.y-y)*K); s=(80 if c=='h' else 45 if c=='w' else -60 if c=='s' else -25 if c=='r' else 0)-abs(d-320)*.35-max(0,d-520)-hypot(x-u.x,(y-u.y)*K)*(.12 if far else .2)
            if not F.sight(x,y,tg.x,tg.y): s-=30 if far else 170
            for f in M: s-=max(0,(330 if far else 270)-hypot(f.x-x,(f.y-y)*K))*.8
            for g in G:
                q=hypot(g.x-x,(g.y-y)*K); s+=28 if 60<q<230 and D(g,M[0])<hypot(M[0].x-x,(M[0].y-y)*K) else 0
            for z in fires: s-=300*(hypot(z[0]-x,(z[1]-y)*K)<z[2]+30)
            L.append((s,x,y))
        L.sort(reverse=True); best=None
        for s,x,y in L[:4]:                    # 적이 여기까지 걸어와야 하는 길이 길수록 안전해요
            w=min(F.way(f.x,f.y,x,y)[2]-hypot(f.x-x,(f.y-y)*K)*.4 for f in M); s+=min(420,w)*.32-(60 if not F.line(u.x,u.y,x,y) else 0)
            if best is None or s>best[0]: best=(s,x,y)
        return best[1:] if best else (u.x,u.y)
    def shooter(u,tg,near,nd,foes,mates,sm):
        if sm and nd<150 and not near.far and t>=u.kt:                                 # 붙잡히기 전에 빠져나가요
            if t>=u.nb and nd<118 and abs(near.y-u.y)*K<40 and F.reach(u,near) and rng.random()<.5: return strike(u,near,1)      # 부채·창으로 밀어내고
            x,y=stand(u,near,foes,mates,1) if war_ else refuge(u,foes,mates,250*p['kite'],10); move(u,x,y); u.plan=('kite',t+1.5); u.kt=t+rng.uniform(2.,3.2); return
        d=D(u,tg)
        if t>=u.nb:
            if (d>540 or not F.sight(u.x,u.y,tg.x,tg.y)) and war_: x,y=stand(u,tg,foes,mates); move(u,x,y,'run'); u.pt=t+.5; return
            if d>540 or not F.sight(u.x,u.y,tg.x,tg.y): x=tg.x+(1 if u.x>=tg.x else -1)*260; x,y=F.snap(x,tg.y); move(u,x,y); u.pt=t+.5; return
            return strike(u,near if u.near and nd<u.mv[1]['R']+36 and abs(near.y-u.y)*K<36 and F.reach(u,near) else tg,1 if u.near and nd<u.mv[1]['R']+36 else 0 if u.near else int(rng.random()<.4) if d<170 else 0)
        if t>=u.pt and war_ and sm:
            x,y=stand(u,tg,foes,mates); q=hypot(x-u.x,(y-u.y)*K); u.pt=t+rng.uniform(.9,1.5)
            if q>24: move(u,x,y,'run' if q>120 else 'walk')
            return
        if t>=u.pt:
            best=None
            for j in range(5 if sm else 1):
                a=rng.uniform(0,6.28); r=rng.uniform(40,130); x,y=u.x+cos(a)*r,u.y+sin(a)*r/K
                if not F.ok(u.x,u.y,x,y): continue
                nr=min(hypot(f.x-x,(f.y-y)*K) for f in foes); c=F.at(x,y); q=min(nr,260)-abs(hypot(tg.x-x,(tg.y-y)*K)-290)*.4+(50 if c=='h' else 30 if c=='w' else -40 if c=='s' else 0)-max(0,abs(x-600)-400)*.4
                if best is None or q>best[0]: best=(q,x,y)
            if best: move(u,best[1],best[2],'walk')
            u.pt=t+rng.uniform(.9,1.5)
    # ── 개전: 양쪽 대표가 달려 나와 한 합을 겨뤄요 ──
    cap=[max(side[s],key=lambda u:u.g['war']) if head[s] is None else side[s][head[s]] for s in(0,1)]; tw=trial or (1,0,0)
    pa,pb=[(sum(w*c.g[k] for w,k in zip(tw,('war','lead','intl')))/sum(tw)+c.mod.get('open',0))*rng.uniform(.88,1.12) for c in cap]; w0,l0=cap if pa>pb else cap[::-1]
    for u in us:
        if stance[u.side]==0: u.cd=max(2.6,u.cd-1.)
        if (stance[u.side]+1)%3==stance[1-u.side]: u.morale*=1+p['edge']
    if len(us)>2 or solo:
        t=1.7; last=t; l0.hp-=l0.max*p['open_hp']; mx,my=F.snap(600,440); way=[]
        for c,s in zip(cap,(-88,88)):
            x,y=F.slide(mx,my,s),my; way.append(F.route(c.x,c.y,x,y) if log else 0); c.x,c.y=x,y
        w0.lock=t+.55; l0.lock=t+.95; shift(l0,34*(1 if l0.side else -1))
        for u in us:
            if u.side==w0.side: u.morale*=1+p['open_morale']
            if u not in cap: x,y=u.x,u.y; d=(1 if u.side==0 else -1)*(70 if not u.back else 30); u.x,u.y=F.slide(x,y,d),y
        S['open']=w0.side; put('open',cap[0].i,cap[1].i,w0.i,int(mx),int(my),way)
    for u in us: u.sdt=None; u.wp=None; u.wt=0
    e.t=t; n=0
    if on:
        for u in us:
            if 'start' in u.ps: u.ps['start'](e,u,u.q)
        if line:                                                   # 먼저 진 장수는 '쓰러진 장수'로 세고, 쓰러지며 거는 저주는 이긴 장수의 다음 대결에 걸려요
            for u in us:
                f=alive(1-u.side)[0]
                if 'fell' in u.ps:
                    for s in(0,1):
                        for k in range(line['lost'][s]): o=Ctx(); o.side=s; o.i=-1-k-3*s; u.ps['fell'](e,u,u.q,o,f if s==u.side else u)
                g=line.get('ghost')
                if g and g.code in('dianwei','yuji') and g.side!=u.side: g.x,g.y=u.x,u.y; g.ps['last'](e,g,g.q,u)
    if log: ev.append([t,'pos',[[int(u.x),int(u.y),u.f,num(u,u.hp),num(u,u.shield),*bits(u)] for u in us]])
    while t<lim and alive(0) and alive(1) and not(stop and stop(us)):
        t=e.t=round(t+DT,2); n+=1; order=[u for u in us if u.hp>0]; rng.shuffle(order)
        fires[:]=[z for z in fires if z[3]>t]
        if e.wait:
            now=[w for w in e.wait if w[0]<=t]; e.wait=[w for w in e.wait if w[0]>t]
            for _,fn in now: fn()
        if on and n%2==0:
            for u in order:
                fn=u.ps.get('tick')
                if fn and u.hp>0 and alive(1-u.side): fn(e,u,u.q)
        for c in sorted(casts,key=lambda c:c['end']):                                  # 고유 기술이 터지는 순간
            if c not in casts: continue
            u=c['u']; left=c['end']-t
            if c['m']['kind']=='front' and c['clash'] is None and .1<left<=.34 and 'try' not in c:          # 내지르는 순간을 보고 비켜서기
                c['try']=1
                for f in alive(1-u.side):
                    if f.lock>t or f.act or t<f.dg or not smart[f.side] or F.at(f.x,f.y)=='s': continue
                    if inside(u,c['m'],f,c['x'],c['y'],c['d']) or f is c['tg'] and D(u,f)<330:
                        if rng.random()<(.10+.20*f.wit*f.agi+.08*f.agi)*p['dodge']: dodge(f,u); c.setdefault('dodged',{})[f.i]=1; S['evade']+=1
            if left<=.001:
                q=c['clash']
                if q and q in casts and q['u'].hp>0: duel(c,q)
                else: impact(c)
        for u in order:
            if u.hp<=0: continue
            if u.sh_t<=t: u.shield=0.
            if u.wk_t<=t: u.weak=1.
            if u.bf_t<=t: u.buff=1.
            if u.bs: remix(u)
            if u.reg: u.hp=min(max(u.max,u.hp),u.hp+u.max*u.reg*DT)
            if u.bn_t>t and u.hp>1: d=min(u.hp-1,u.burn*DT*u.bk); u.hp-=d; S['sigdmg']+=d; on and dip(u,min(alive(1-u.side) or [u],key=lambda f:D(u,f)))
            for z in fires:
                if hypot(z[0]-u.x,(z[1]-u.y)*K)<z[2]*.8 and u.hp>1: d=min(u.hp-1,5.*DT); u.hp-=d; S['sigdmg']+=d
            a=u.act
            if a:
                if a['k']=='atk':
                    if not a['seen'] and t>=a['hit']-.21:                              # 상대가 보고 피하거나 막아요
                        a['seen']=True; f=a['tg']
                        if f.hp>0 and f.lock<=t and not f.act and not a['rush'] and not a['turn']:
                            b=f.plan and f.plan[0]=='retreat'; q=0 if t<f.dg or F.at(f.x,f.y)=='s' or not smart[f.side] else (.08+.13*f.wit+.12*f.agi)*p['dodge']*(.6 if b else 1)+f.dod; r=rng.random()
                            if r<q: dodge(f,u,u.code in('lubu','guanyu') and a['i']==0)
                            elif not b and not u.pierce and r<q+f.par+.13+.08*f.g['lead']/100+(.1 if stance[f.side]==2 else 0): a['parry']=1; f.goal=None; f.f=1 if u.x>f.x else -1
                    if not a['done'] and t>=a['hit']-.001: a['done']=True; land(u,a)
                    if u.act is a and t>=a['free'] and a['done']:
                        u.act=None; u.x+=a['m']['dx']*u.f if F.ok(u.x,u.y,u.x+a['m']['dx']*u.f,u.y) else 0; f=a['tg']; u.combo+=1
                        if f.hp>0 and not a['far'] and u.combo<2 and rng.random()<.22+.3*u.bold: u.nb=t
                        else:
                            u.combo=0; u.nb=t+(.25 if u.undy>t else p['gap'])*rng.uniform(.75,1.3)*(.95 if stance[u.side]==0 else 1)*(1.25 if a['far'] else 1)/u.kr; u.pt=0
                            if not a['far'] and smart[u.side] and not f.far and u.undy<=t and (u.bait or rng.random()<.62-.25*u.bold):           # 치고 물러서기
                                b=-u.f*rng.uniform(64,92)
                                if F.ok(u.x,u.y,u.x+b,u.y): hop(u,b)
                elif a['k'] in('hop','dodge') and t>=a['end']: u.act=None
            if u.lock>t+.001 or u.act: continue
            if t>=u.think or u.goal is None: u.think=t+.2; think(u)
            if u.act or u.lock>t+.001: continue
            steer(u); face(u,u.tgt)
            if t-u.calm>1.3 and u.cd>t and min((D(u,f) for f in alive(1-u.side)),default=999)>210: u.cd-=.05       # 싸움에서 벗어나 숨을 고르면 기술이 빨리 차요
        lead.append([sum(u.hp/u.max for u in side[s]) for s in(0,1)])
        if n%5==0:                                   # 겹쳐 보이는 정도(화면에서 몸이 포개진 쌍, 셋 이상 뭉친 때)
            A=[u for u in us if u.hp>0]; q=[sum(o is not u and abs(o.x-u.x)<52 and abs(o.y-u.y)<34 for o in A) for u in A]; S['jam']=S.get('jam',0)+sum(q)/2; S['crowd']=S.get('crowd',0)+(max(q,default=0)>1); S['nn']=S.get('nn',0)+1
        if log and n%2==0: ev.append([t,'pos',[[int(u.x),int(u.y),u.f,num(u,u.hp),num(u,u.shield),*bits(u)] for u in us]])
    h=[sum(max(0,u.hp)/u.max for u in side[s]) for s in(0,1)]; ended=not(alive(0) and alive(1)); win=h[0]>h[1] or h[0]==h[1] and S.get('lf')==0; w=0 if win else 1; worst=max((x[1-w]-x[w] for x in lead),default=0); sw=0; cur=0
    for x in lead:
        d=x[0]-x[1]
        if abs(d)>.25 and (d>0)!=(cur>0): sw+=cur!=0; cur=d
    S['jam']=S.get('jam',0)/max(1,S.get('nn',1)); S['crowd']=S.get('crowd',0)/max(1,S.get('nn',1)); S.update(t=t,win=win,ko_end=ended,worst=worst,swing=sw,share=h,units=us,ev=ev)
    if war_: S['left']=[sum(max(0,u.hp)/u.per for u in side[s]) for s in(0,1)]
    return S

def record(r,name,seed):
    """화면(static/samguk/field)에 보낼 기록. far: 1 바람·기운을 날림, 2 화살을 쏨 · max: 체력 또는 병사 수"""
    U=[]
    for u in r['units']:
        p=u.pd; war=u.typ is not None
        d=dict(code=u.code,rig=u.rig,name=u.g['name'],group=u.g['group'],art=u.g['artName'],side=u.side,slot=u.slot,far=(2 if u.mk in('volley','snipe') or u.g['skill']=='archery' or u.typ==2 else 1) if u.far else 0,max=round(u.men*W['show']) if war else round(u.max))
        if war: d['typ']=u.typ
        if p: d.update(pn=p['name'],ph=p['hanja'])
        U.append(d)
    return dict(map=name,seed=seed,t=round(r['t'],1),win=r['win'],units=U,ev=r['ev'])
