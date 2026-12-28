"""장수 97명의 패시브. 한 장수에 하나, 그 장수의 일화에서 나온 '순간' 하나예요.
설명 글의 {값}은 아래 숫자에서 바로 채워서 규칙과 글이 어긋나지 않아요. 함수 이름이 발동하는 때예요:
start 시작 · tick 0.2초마다 · atk/dfn 자신이 주고받는 피해 배수 · tatk/tdfn 우리 편 전체의 배수 · soak 우리 편이 맞을 피해를 고침 · hit 맞힘 · hurt 맞음
low 자기 체력이 x% 아래 · mlow 동료 체력이 x% 아래 · brink 쓰러질 순간 · save 동료가 쓰러질 순간 · kill 쓰러뜨림 · last 자신이 쓰러짐 · fell 다른 누군가 쓰러짐
used 자기 고유 기술 뒤 · sig 다른 장수의 고유 기술 뒤 · aim 적이 고유 기술을 모으기 시작 · ev 피한 뒤 · charm 자신을 치려는 적 · held 굳었을 때 · parry 막은 순간 · pref 노릴 적 고르기"""
from types import SimpleNamespace as NS
PAS,KIND={},{}                                                          # KIND: 고유 패시브가 없는 장수가 3성부터 얻는 특기별 패시브
def _into(book):
    def make(code,name,hanja,text,flag=None,**q):
        def deco(cls): book[code]=dict(name=name,hanja=hanja,text=text,q=NS(**q),keys=list(q),flag=flag or {},on={k:v for k,v in vars(cls).items() if callable(v)}); return cls
        return deco
    return make
A,B=_into(PAS),_into(KIND)
def text(code): p=PAS.get(code) or KIND[code]; return p['text'].format(**{k:(int(v) if float(v)==int(v) else v) for k,v in vars(p['q']).items()})
W4='약화'
# ── 위 ──────────────────────────────────────────────
@A('caocao','망매지갈','望梅止渴','우리 편 체력 합이 처음 절반 아래로 떨어지면, 모두가 {T}초 동안 공격력이 {a}%, 이동 속도가 {v}% 올라요.',a=38,T=10,v=25)
class _:
    def tick(e,u,q):
        if not u.once and e.share(u)<.5: u.once=1; e.say(u); [e.buff(m,q.T,atk=1+q.a/100,spd=1+q.v/100) for m in e.team(u)]
@A('simayi','은인자중','隱忍自重','적이 고유 기술을 쓸 때마다 참아 두었다가, 다음 고유 기술의 위력을 {p}%씩(세 번까지) 올려요.',p=30)
class _:
    def sig(e,u,q,w,n):
        if w.side!=u.side: u.st=min(3,u.st+1)
    def atk(e,u,q,f,sig): return 1+q.p/100*u.st if sig else 1
    def used(e,u,q,L):
        if u.st: e.say(u)
        u.st=0
@A('zhangliao','요래요래','遼來遼來','적마다 처음 맞히는 순간 그 적이 겁을 먹어 {s}초 굳고, {T}초 동안 공격력이 {w}% 떨어져요.',s=1.3,w=35,T=4)
class _:
    def hit(e,u,q,f,sig,d):
        if f.i not in u.met: u.met.add(f.i); e.say(u,f); e.hold(f,q.s); e.weak(f,1-q.w/100,q.T)
@A('guojia','선견','先見','적의 고유 기술을 {n}번까지 미리 읽어 알려 줘요. 그 기술의 피해가 {d}% 줄어요.',d=30,n=3)
class _:
    def aim(e,u,q,c):
        if u.st<q.n and c['m']['kind']!='aid': u.st+=1; c['k']=c.get('k',1.)*(1-q.d/100); e.say(u,c['u'])
@A('xunyu','왕좌지재','王佐之才','동료가 고유 기술을 쓰면 그 동료의 체력을 {h}% 채우고, 다음 고유 기술이 {c}초 빨리 차요.',h=4,c=1.5)
class _:
    def sig(e,u,q,w,n):
        if w.side==u.side: e.say(u,w); e.heal(w,q.h/100); w.cd-=q.c
@A('xiahoudun','발시담정','拔矢啖睛','고유 기술에 맞아도 움찔하지 않고, 때린 적에게 {T}초 동안 {a}% 더 아프게 덤벼들어요.',a=70,T=7)
class _:
    def hurt(e,u,q,s,sig,d):
        if sig and e.t>=u.ct: u.ct=e.t+8; u.firm=e.t+q.T; u.grud=(s,e.t+q.T); u.tgt=s; u.tt=e.t+q.T; e.say(u,s)
    def atk(e,u,q,f,sig): return 1+q.a/100 if u.grud and f is u.grud[0] and e.t<u.grud[1] else 1
@A('xiahouyuan','육일천리','六日千里','발이 {v}% 빠르고, 달려가서 치는 첫 공격이 {a}% 더 아파요. 그 기세로 {T}초 동안 공격 속도가 {r}% 올라요.',flag=dict(dash=90),a=110,v=15,r=35,T=3)
class _:
    def start(e,u,q): e.buff(u,999,spd=1+q.v/100)
    def atk(e,u,q,f,sig): 
        if sig or not u.ran: return 1
        e.mark(u,f); e.buff(u,q.T,rate=1+q.r/100,key='xy'); return 1+q.a/100
@A('caoren','번성 사수','樊城死守','체력을 잃을수록 단단해져요. 받는 피해가 {d}%까지 줄어요.',d=32,x=50)
class _:
    def low(e,u,q,s): e.say(u)
    def dfn(e,u,q,s,sig): return 1-q.d/100*(1-u.hp/u.max)
@A('xuhuang','장구직입','長驅直入','그의 공격은 무기로 막을 수 없어요. 동료를 노리는 적에게는 {a}% 더 아파요.',flag=dict(pierce=1),a=70)
class _:
    def atk(e,u,q,f,sig): 
        if not f.tgt or f.tgt is u or f.tgt.side!=u.side: return 1
        e.mark(u,f); return 1+q.a/100
@A('zhanghe','교변','巧變','상대에 따라 싸우는 법을 바꿔요. 바짝 붙어 싸우는 적에게는 받는 피해가 {d}% 줄고, 멀리서 싸우는 적은 {a}% 더 아프게 쳐요.',a=45,d=16)
class _:
    def atk(e,u,q,f,sig): 
        if not f.far: return 1
        e.mark(u,f); return 1+q.a/100
    def dfn(e,u,q,s,sig):
        if s.far: return 1
        e.mark(u,s); return 1-q.d/100
@A('dianwei','고지악래','古之惡來','쓰러지는 순간 둘레의 적이 {s}초 동안 겁에 질려 움직이지 못하고, {T}초 동안 공격력이 {w}% 떨어져요.',s=3.3,w=25,T=8)
class _:
    def last(e,u,q,s): L=e.near(u,330); e.say(u,*L); [(e.hold(f,q.s,1),e.weak(f,1-q.w/100,q.T)) for f in L]
@A('xuchu','웃통 벗기','裸衣','체력이 {x}% 아래로 떨어지면 갑옷을 벗어 던져 공격력이 {a}% 오르고, 받는 피해도 {d}% 늘어요.',a=60,d=10,x=55)
class _:
    def low(e,u,q,s): e.say(u); e.buff(u,999,atk=1+q.a/100,dr=1+q.d/100)
@A('xunyou','십이기책','十二奇策','고유 기술을 쓸 때마다 다른 꾀를 하나씩 보태요: 적 기술 {c}초 늦추기, 우리 편 보호막 {s}%, 적 발 묶기 {h}초.',s=5,c=1.8,h=.8)
class _:
    def used(e,u,q,L):
        k=u.st%3; u.st+=1; e.say(u,k=k)
        if k==0:
            for f in e.foes(u): f.cd=max(f.cd,e.t)+q.c
        if k==1: [e.shield(m,q.s/100,8) for m in e.team(u)]
        if k==2: [e.hold(f,q.h) for f in e.foes(u)]
@A('jiaxu','독사','毒士','가까이서 때린 적은 독에 물려 {T}초 동안 체력을 잃어요.',b=12,T=3)
class _:
    def hurt(e,u,q,s,sig,d):
        if not sig and e.D(u,s)<175:
            if s.bn_t<=e.t: e.say(u,s)
            e.burn(s,q.b,q.T,u)
@A('dengai','음평 험로','陰平險路','싸움이 시작되고 {t}초 뒤 모습을 감추고 돌아가, 가장 뒤에 선 적의 등 뒤를 쳐요. 그 공격이 {a}% 더 아프고 적을 {s}초 굳혀요.',a=200,s=1.5,t=6)
class _:
    def tick(e,u,q):
        if not u.once and e.t>=q.t and not u.act: u.once=1; f=max(e.foes(u),key=lambda f:(f.far,f.g['intl'])); u.hide=e.t+5; e.buff(u,5,spd=1.45); u.tgt=f; u.tt=e.t+5; u.nb=e.t; u.next=1+q.a/100; u.res=f; e.say(u,f)
    def hit(e,u,q,f,sig,d):
        if u.res and not sig: u.res=None; e.hold(f,q.s,1)
@A('zhonghui','야심','野心','적이든 동료든 누가 쓰러질 때마다 공격력이 {a}%씩 올라요.',a=16)
class _:
    def fell(e,u,q,o,s): e.say(u); e.buff(u,999,atk=1+q.a/100)
@A('chengyu','십면매복','十面埋伏','처음 다가온 적 {n}명이 차례로 매복에 걸려 {s}초 굳고 체력을 {p}% 잃어요.',p=5,s=1.2,n=3)
class _:
    def tick(e,u,q):
        for f in e.near(u,140):
            if f.i not in u.met and len(u.met)<q.n: u.met.add(f.i); e.say(u,f); e.hold(f,q.s); e.wound(u,f,f.max*q.p/100)
@A('pangde','대관결전','擡棺決戰','체력이 {x}% 아래로 떨어지면 물러서지도 움찔하지도 않고, 공격력이 {a}% 올라요.',a=26,x=55)
class _:
    def low(e,u,q,s): e.say(u); u.firm=999; u.brave=1; e.buff(u,999,atk=1+q.a/100)
@A('caopi','선양','禪讓','동료가 쓰러지면 그 기세를 물려받아, 고유 기술이 바로 차고 보호막 {s}%를 둘러요.',s=35)
class _:
    def fell(e,u,q,o,s):
        if o.side==u.side: e.say(u); u.cd=min(u.cd,e.t+.3); e.shield(u,q.s/100,10)
@A('simashi','침착','沈着','우리 편이 굳거나 비틀거리는 시간이 {d}% 짧아요.',d=70)
class _:
    def start(e,u,q):
        e.say(u)
        for m in e.team(u): m.kl*=1-q.d/100
@A('haozhao','진창 사수','陳倉死守','고유 기술의 피해를 {d}% 덜 받아요. 맞을 때마다 막는 법을 익혀 {d}%씩(두 번까지) 더 줄어요.',d=17)
class _:
    def dfn(e,u,q,s,sig): return 1-q.d/100*min(3,u.st+1) if sig else 1
    def hurt(e,u,q,s,sig,d):
        if sig:
            u.st+=1
            if u.st<4: e.say(u)
# ── 촉 ──────────────────────────────────────────────
@A('liubei','도원결의','桃園結義','동료가 쓰러지면 남은 우리 편 모두의 공격력이 {a}% 오르고, 고유 기술이 {c}초 빨리 차요.',a=35,c=3)
class _:
    def fell(e,u,q,o,s):
        if o.side==u.side:
            e.say(u)
            for m in e.team(u): e.buff(m,999,atk=1+q.a/100); m.cd-=q.c
@A('guanyu','오관참장','五關斬將','적을 쓰러뜨릴 때마다 체력을 {h}% 되찾고 고유 기술이 바로 차요.',h=30)
class _:
    def kill(e,u,q,f): u.st+=1; e.say(u,k=u.st); e.heal(u,q.h/100); u.cd=min(u.cd,e.t+.6)
@A('zhangfei','만인지적','萬人之敵','적 둘 이상에게 둘러싸이거나 다리 위에서 맞서면, 받는 피해가 {d}% 줄고 움찔하지 않아요.',d=15)
class _:
    def tick(e,u,q):
        n=len(e.near(u,235))
        if n>1 or n and e.F.at(u.x,u.y)=='b':
            if e.t>u.ct: e.say(u,k=n>1)
            u.ct=e.t+1.2; u.firm=max(u.firm,e.t+.5); e.buff(u,.5,dr=1-q.d/100,key='mi')
@A('zhaoyun','단기구주','單騎救主','동료 체력이 {x}% 아래로 떨어지면 나는 듯이 달려가 보호막 {s}%를 씌우고, 그 적을 떼어 놓아요.',s=30,x=45)
class _:
    def mlow(e,u,q,m,s): u.res=(m,s,e.t+4); e.buff(u,3,spd=1.7); e.say(u,m)
    def tick(e,u,q):
        if u.res:
            m,s,end=u.res
            if m.hp<=0 or e.t>end: u.res=None
            elif e.D(u,m)<185: e.shield(m,q.s/100,6); u.tgt=s if s.hp>0 else u.tgt; u.tt=e.t+2.5; u.nb=min(u.nb,e.t); u.plan=None; u.res=None; e.aid(u,m)
            elif not u.act and u.lock<=e.t: e.go(u,m.x+(60 if u.x>m.x else -60),m.y); u.plan=('guard',e.t+.5)
@A('zhugeliang','공성계','空城計','체력이 {x}% 아래에서 적이 바짝 붙으면 한 번 태연히 부채만 부쳐요. 적은 함정인 줄 알고 {T}초 동안 다가오지 못하고 고유 기술도 {c}초 늦어져요. 그 틈에 자신의 고유 기술은 바로 차요.',flag=dict(one=1),T=5,c=3,x=65)
class _:
    def tick(e,u,q):
        if not u.once and u.hp<u.max*q.x/100 and not(u.act and u.act['k']=='sig') and any(not f.far for f in e.near(u,205)):
            L=e.near(u,380); u.once=1; u.act=None; u.lock=e.t+1.; u.goal=None; u.cd=min(u.cd,e.t+1.5); e.say(u,*L,end=e.t+q.T)
            for f in L: f.awe=e.t+q.T; f.awer=u; f.cd=max(f.cd,e.t)+q.c; e.hold(f,.9); f.plan=None; f.goal=None; e.back(f,u)
@A('machao','금마초','錦馬超','체력이 절반 아래인 적이나 달아나는 적을 {v}% 빠르게 쫓아가 {a}% 더 아프게 쳐요.',a=50,v=25)
class _:
    def atk(e,u,q,f,sig): return 1+q.a/100 if f.hp<.5*f.max or f.plan and f.plan[0] in('retreat','kite') else 1
    def tick(e,u,q):
        f=u.tgt
        if f and f.hp>0 and(f.hp<.5*f.max or f.plan and f.plan[0] in('retreat','kite')):
            if e.t>u.ct: e.say(u,f)
            u.ct=e.t+2.; e.buff(u,.5,spd=1+q.v/100,key='ma')
    def pref(e,u,q,f): return -70 if f.hp<.5*f.max else 0
@A('huangzhong','백발백중','百發百中','같은 적을 이어서 맞힐 때마다 {a}%씩(네 번까지) 더 아파요. 다른 적을 맞히면 처음부터 다시 쌓아요.',a=12)
class _:
    def atk(e,u,q,f,sig): return 1+q.a/100*u.st if f is u.pf else 1
    def hit(e,u,q,f,sig,d): 
        u.st=min(4,u.st+1) if f is u.pf else 1
        if u.st==4: e.mark(u,f)
    def pref(e,u,q,f): return -90 if f is u.pf else 0
@A('pangtong','연환계','連環計','고유 기술에 맞은 적과 그 곁의 적을 {T}초 동안 쇠사슬로 묶어요. 하나가 맞으면 나머지도 그 피해의 {p}%를 받아요.',p=65,T=8)
class _:
    def used(e,u,q,L):
        if L:
            o=[f for f in e.foes(u) if f not in L]
            if len(L)==1 and o: L=L+[min(o,key=lambda f:e.D(f,L[0]))]
            e.say(u,*L); [setattr(f,'link',(e.t+q.T,q.p/100)) for f in L]
@A('fazheng','은원분명','恩怨分明','자신을 때린 적을 기억해요. 맞은 횟수마다 그 적에게 {a}%씩(다섯 번까지) 더 아프게 갚아요.',a=25)
class _:
    def hurt(e,u,q,s,sig,d): u.mem[s.i]=min(5,u.mem.get(s.i,0)+1)
    def atk(e,u,q,f,sig):
        n=u.mem.get(f.i,0)
        if n>1: e.mark(u,f)
        return 1+q.a/100*n
@A('jiangwei','구벌중원','九伐中原','몇 번이고 다시 북으로 나서요. 고유 기술을 쓸 때마다 다음 고유 기술이 {c}초씩 더 빨리 차고, 위력이 {p}%씩 올라요.',c=3.5,p=20)
class _:
    def used(e,u,q,L): u.st+=1; e.say(u,k=u.st); u.cd-=min(6.,q.c*u.st); u.big=1+q.p/100*u.st
@A('weiyan','자오곡 기습','子午谷','적의 등 뒤나 동료 반대편에서 치면 {a}% 더 아파요.',flag=dict(rear=1),a=50)
class _:
    def atk(e,u,q,f,sig): 
        if (u.x-f.x)*f.f>=0 and not any((m.x-f.x)*(u.x-f.x)<0 and e.D(m,f)<170 for m in e.mates(u)): return 1
        e.mark(u,f); return 1+q.a/100
@A('xushu','파진','破陣','적이 고유 기술을 쓰면 드러난 틈을 짚어 줘요. {T}초 동안 우리 편이 그 적을 {a}% 더 아프게 쳐요.',a=35,T=6)
class _:
    def sig(e,u,q,w,n):
        if w.side!=u.side: e.say(u,w); w.vul=e.t+q.T; w.vk=1+q.a/100
@A('madai','등 뒤의 칼','背後一刀','고유 기술을 모으거나 막 쓴 적을 치면 {a}% 더 아파요.',a=140)
class _:
    def atk(e,u,q,f,sig): 
        if not(f.act and f.act['k']=='sig') and e.t-f.sigt>=2.: return 1
        e.mark(u,f); return 1+q.a/100
    def pref(e,u,q,f): return -170 if f.act and f.act['k']=='sig' or e.t-f.sigt<1. else 0
@A('guanping','부자 협공','父子協攻','동료와 같은 적을 노리면 둘 다 {a}% 더 아프게 쳐요.',a=25)
class _:
    def tatk(e,u,q,m,f,sig): 
        if not(u.tgt is f if m is not u else any(o.tgt is f for o in e.mates(u))): return 1
        e.mark(u,m,f); return 1+q.a/100
    def pref(e,u,q,f): return -130*any(o.tgt is f for o in e.mates(u))
@A('yanyan','단두장군','斷頭將軍','약화, 화상, 중독에 걸리지 않아요. 체력이 {x}% 아래면 움찔하지도 않고 받는 피해가 {d}% 줄어요.',flag=dict(pure=1),d=20,x=55)
class _:
    def low(e,u,q,s): e.say(u); u.firm=999; e.buff(u,999,dr=1-q.d/100)
@A('wangping','패잔병 수습','街亭收兵','동료가 쓰러지면 남은 우리 편에게 보호막 {s}%를 씌우고 체력을 {h}% 채워요.',s=22,h=12)
class _:
    def fell(e,u,q,o,s):
        if o.side==u.side: e.say(u); [(e.shield(m,q.s/100,10),e.heal(m,q.h/100)) for m in e.team(u)]
# ── 오 ──────────────────────────────────────────────
@A('sunjian','선등','先登','싸움이 시작되면 맨 먼저 달려들어요. {T}초 동안 공격력이 {a}%, 이동 속도가 {v}% 올라요.',a=60,T=13,v=20)
class _:
    def start(e,u,q): e.say(u); e.buff(u,q.T,atk=1+q.a/100,spd=1+q.v/100)
@A('sunce','파죽지세','破竹之勢','적의 체력이 절반 아래로 떨어지거나 적이 쓰러질 때마다 공격력, 공격 속도, 이동 속도가 {a}%씩 올라 끝까지 남아요.',a=6)
class _:
    def up(e,u,q): k=1+q.a/100; e.say(u); e.buff(u,999,atk=k,spd=k,rate=k)
    def tick(e,u,q):
        for f in e.foes(u):
            if f.i not in u.met and f.hp<.5*f.max: u.met.add(f.i); u.ps['up'](e,u,q)
    def fell(e,u,q,o,s):
        if o.side!=u.side: u.met.add(o.i); u.ps['up'](e,u,q)
@A('sunquan','결단','決斷','남은 수가 적보다 적지 않으면 우리 편 공격력이 {a}% 오르고, 적으면 받는 피해가 {d}% 줄어요.',a=8,d=16)
class _:
    def start(e,u,q): e.say(u)
    def fell(e,u,q,o,s):
        n=e.count(u.side)<e.count(1-u.side)
        if n!=u.st: u.st=n; e.say(u,k=n)
    def tatk(e,u,q,m,f,sig): return 1+q.a/100 if e.count(u.side)>=e.count(1-u.side) else 1
    def tdfn(e,u,q,m,s,sig): return 1-q.d/100 if e.count(u.side)<e.count(1-u.side) else 1
@A('zhouyu','옮겨붙는 불','延燒','주유가 지른 불은 {T}초 동안 타고, 가까이 선 적에게 옮겨붙어요. 불붙은 적은 우리 편 모두에게 {a}% 더 아프게 맞아요.',a=20,T=6,R=170)
class _:
    def tick(e,u,q):
        L=e.foes(u)
        for f in L:
            if f.bn_t>e.t+.2 and f.burn>0:
                for o in L:
                    if o is not f and o.bn_t<=e.t and o.i not in u.met and e.D(o,f)<q.R: u.met.add(o.i); e.burn(o,f.burn/e.A(u),q.T,u); e.say(u,f,o)
    def used(e,u,q,L): u.met.clear(); [setattr(f,'bn_t',max(f.bn_t,e.t+q.T)) for f in L if f.burn>0]
    def tatk(e,u,q,m,f,sig): return 1+q.a/100 if f.bn_t>e.t else 1
@A('luxun','이일대로','以逸待勞','적이 지칠 때를 기다려요. 싸움이 {t}초를 넘기면 적 모두의 공격력이 {w}% 떨어지고, 자신의 고유 기술은 위력이 {p}% 올라요.',p=50,w=8,t=15)
class _:
    def atk(e,u,q,f,sig): return 1+q.p/100 if sig and u.once else 1
    def tick(e,u,q):
        if not u.once and e.t>=q.t: u.once=1; e.say(u,*e.foes(u)); [e.buff(f,999,atk=1-q.w/100) for f in e.foes(u)]
@A('lumeng','백의도강','白衣渡江','먼저 칠 때까지 적이 알아보지 못해요. 그 첫 공격이 {a}% 더 아프고 적을 {s}초 굳혀요.',a=160,s=1.5)
class _:
    def start(e,u,q): u.hide=12.; u.next=1+q.a/100
    def hit(e,u,q,f,sig,d):
        if not u.once: u.once=1; e.say(u,f); e.hold(f,q.s)
@A('ganning','백기야습','百騎劫營','적마다 처음 맞힐 때 고유 기술이 차는 시간을 {c}초씩 빼앗아 와요.',c=5)
class _:
    def hit(e,u,q,f,sig,d):
        if f.i not in u.met: u.met.add(f.i); e.say(u,f); f.cd=max(f.cd,e.t)+q.c; u.cd-=q.c
    def pref(e,u,q,f): return 0 if f.i in u.met else -80
@A('taishici','쌍시','雙矢','공격이 {n}번 맞을 때마다 화살 한 대가 뒤따라 {p}%의 피해를 더 줘요.',p=110,n=3)
class _:
    def hit(e,u,q,f,sig,d):
        if not sig:
            u.st+=1
            if u.st%q.n==0 and f.hp>0: e.say(u,f); e.wound(u,f,d*q.p/100)
@A('lusu','손유동맹','孫劉同盟','가장 약해진 동료가 맞는 피해의 {p}%를 대신 떠안아요. 떠안은 피해는 절반만 받아요.',p=16)
class _:
    def soak(e,u,q,m,s,d,sig):
        if m is u or u.hp<.15*u.max or m.hp/m.max>min(o.hp/o.max for o in e.team(u) if o is not u)+1e-9: return d
        x=d*q.p/100; u.hp=max(1,u.hp-x*.5); e.aid(u,m); return d-x
@A('huanggai','고육지계','苦肉之計','체력을 {x}% 잃을 때마다 고유 기술이 {c}초 빨리 차고, 다음 고유 기술의 위력이 {p}%씩 올라요.',c=3,x=15,p=15)
class _:
    def hurt(e,u,q,s,sig,d):
        u.acc+=d/u.max*100
        while u.acc>=q.x: u.acc-=q.x; u.cd-=q.c; u.big+=q.p/100; e.say(u)
@A('lukang','서릉 대치','西陵對峙','노리는 적의 발을 {v}% 묶고, 그 적이 주는 피해를 {w}% 줄여요.',w=14,v=30)
class _:
    def tick(e,u,q):
        f=u.tgt
        if f and f.hp>0 and e.D(u,f)<340: e.mark(u,f); e.buff(f,.5,spd=1-q.v/100,atk=1-q.w/100,key='lk')
@A('zhoutai','열두 상처','身被十二創','맞을 때마다 받는 피해가 {d}%씩(여섯 번까지) 줄어요. 체력이 절반 아래인 동료가 맞을 때는 피해의 {g}%를 대신 맞아요.',d=3,g=16)
class _:
    def dfn(e,u,q,s,sig): return 1-q.d/100*min(6,u.st)
    def hurt(e,u,q,s,sig,d): u.st+=1
    def soak(e,u,q,m,s,d,sig):
        if m is u or m.hp>.5*m.max or u.hp<.2*u.max or e.D(u,m)>420: return d
        u.hp=max(1,u.hp-d*q.g/100*(1-q.d/100*min(6,u.st))); u.st+=1; e.aid(u,m); return d*(1-q.g/100)
@A('chengpu','세 주군의 노장','三世老將','상대의 공격을 {p}% 더 자주 막아 내고, 막은 뒤의 반격이 {a}% 더 아파요.',flag=dict(par='p',cntk='a'),p=55,a=130)
class _:
    def parry(e,u,q,s): e.mark(u,s)
@A('xusheng','의성','疑城','고유 기술에 맞아 체력이 {x}% 아래로 떨어질 우리 편을 가짜 성벽이 {n}번 가려, 그 피해를 {d}% 막아 줘요.',d=40,n=1,x=40)
class _:
    def soak(e,u,q,m,s,d,sig):
        if sig and u.st<q.n and m.hp-d<m.max*q.x/100: u.st+=1; m.firm=e.t+.05; e.say(u,m); return d*(1-q.d/100)
        return d
@A('dingfeng','설중단병','雪中短兵','갑옷을 벗고 짧은 칼로 파고들어, 기본 공격이 {r}% 빨라요.',r=17)
class _:
    def start(e,u,q): e.say(u); e.buff(u,999,rate=1+q.r/100)
@A('zhugeke','동흥 제방','東興堤','둘레의 적은 진창에 빠져 이동이 {v}%, 공격이 {r}% 느려져요.',r=15,v=30)
class _:
    def tick(e,u,q):
        L=e.near(u,250)
        if L: e.mark(u,*L)
        for f in L: e.buff(f,.5,spd=1-q.v/100,rate=1-q.r/100,key='dk')
# ── 군웅 ─────────────────────────────────────────────
@A('lubu','인중여포','人中呂布','체력이 1 아래로 떨어지면 포효하며 가까운 적에게 뛰어들어, 땅을 내리찍고 방천화극을 한 바퀴 돌려 베어요. {T}초 동안 쓰러지지 않고 공격력이 {a}%, 공격 속도가 {r}%, 이동 속도가 {v}% 올라요. 한 판에 한 번이에요.',flag=dict(one=1),a=10,r=40,v=25,T=3.5)
class _:
    def brink(e,u,q,s):
        if u.once: return False
        u.once=1; u.hp=1.; u.undy=u.firm=e.t+q.T; u.bn_t=u.wk_t=0; u.weak=1.; u.brave=1; e.drop(u,1.); u.plan=u.goal=None; u.cd=max(u.cd,e.t+1.)
        e.buff(u,q.T,atk=1+q.a/100,rate=1+q.r/100,spd=1+q.v/100); e.say(u,end=u.undy); e.pounce(u); return True
@A('yuanshao','사세삼공','四世三公','싸움이 시작될 때 우리 편 모두에게 보호막 {s}%를 둘러요. {T}초 동안 남아요.',s=7,T=14)
class _:
    def start(e,u,q): e.say(u); [e.shield(m,q.s/100,q.T) for m in e.team(u)]
@A('dongzhuo','징발','徵發','체력이 {x}% 아래로 떨어지면 동료의 체력을 {p}%씩 빼앗아 네 배로 불려 채워요.',p=3,x=45)
class _:
    def low(e,u,q,s):
        g=0
        for m in e.mates(u): x=min(m.max*q.p/100,m.hp-1); m.hp-=x; g+=x/m.max
        e.say(u,*e.mates(u)); e.heal(u,g*4)
@A('zhangjiao','부적 물','符水','체력이 {x}% 아래로 떨어진 동료에게 부적 태운 물을 먹여 {h}% 채워요. 동료마다 한 번이에요.',h=9,x=45)
class _:
    def mlow(e,u,q,m,s): e.say(u,m); e.heal(m,q.h/100)
@A('diaochan','미인계','美人計','초선을 처음 치려던 적은 마음이 흔들려 {T}초 동안 자기 편을 쳐요. 적마다 한 번이에요.',T=1.4)
class _:
    def charm(e,u,q,f):
        if f.i in u.met or not(e.mates(f) or e.lone): return False
        u.met.add(f.i);
        if e.lone: e.say(u,f); e.hold(f,q.T,1); return True
        f.chm=e.t+q.T; f.plan=None; e.say(u,f,end=f.chm); return True
@A('chengong','복양의 덫','濮陽火計','우리 편 하나에게 적 둘 이상이 달라붙으면 덫이 터져 {s}초 굳히고 불을 질러요. 다시 놓는 데 {n}초 걸려요.',s=0.6,n=12,b=5)
class _:
    def tick(e,u,q):
        if e.t<u.ct: return
        for m in e.team(u):
            L=[f for f in e.near(m,140) if not f.far]
            if len(L)>1: u.ct=e.t+q.n; e.say(u,*L); [(e.hold(f,q.s),e.burn(f,q.b,3,u)) for f in L]; return
@A('yanliang','하북상장','河北上將','적마다 처음 {n}번은 {a}% 더 아프게 맞아요.',a=34,n=3)
class _:
    def atk(e,u,q,f,sig): return 1+q.a/100 if u.mem.get(f.i,0)<q.n else 1
    def hit(e,u,q,f,sig,d):
        u.mem[f.i]=u.mem.get(f.i,0)+1
        if u.mem[f.i]==1: e.say(u,f)
@A('wenchou','안량의 복수','復讐','동료를 때린 적에게 {a}% 더 아프게 덤벼요. 동료를 쓰러뜨린 적은 {v}% 빠르게 끝까지 쫓아가 두 배로 갚아요.',a=80,v=20)
class _:
    def fell(e,u,q,o,s):
        if o.side==u.side and s.side!=u.side: e.say(u,s,k=1); u.grud=(s,999); u.tgt=s; u.tt=999; e.buff(u,999,spd=1+q.v/100)
    def atk(e,u,q,f,sig):
        if u.grud and f is u.grud[0]: return 1+q.a/50
        if not any(m.byw is f and e.t-m.byt<4 for m in e.mates(u)): return 1
        e.mark(u,f); return 1+q.a/100
    def pref(e,u,q,f): return -70 if any(m.byw is f and e.t-m.byt<3 for m in e.mates(u)) else 0
@A('gongsunzan','백마의종','白馬義從','흰 말을 타고 {v}% 빠르게 움직이며, 화살과 술법에 맞는 피해가 {d}% 줄어요.',d=35,v=15)
class _:
    def start(e,u,q): e.buff(u,999,spd=1+q.v/100)
    def dfn(e,u,q,s,sig): 
        if not s.far and not(sig and s.m['kind']!='front'): return 1
        e.mark(u,s); return 1-q.d/100
@A('gaoshun','함진영','陷陣營','그의 공격은 무기로 막을 수 없어요. 굳거나 비틀거리는 적을 {a}% 더 아프게 쳐요.',flag=dict(pierce=1),a=50)
class _:
    def atk(e,u,q,f,sig): 
        if f.lock<=e.t+.12 or f.act and f.act['k']=='sig': return 1
        e.mark(u,f); return 1+q.a/100
    def pref(e,u,q,f): return -110 if f.lock>e.t+.3 else 0
@A('mateng','서량 기병','西涼鐵騎','우리 편 모두의 발이 {v}% 빨라지고, 달려가서 치는 첫 공격이 {a}% 더 아파요.',a=80,v=18)
class _:
    def start(e,u,q): e.say(u); [e.buff(m,999,spd=1+q.v/100) for m in e.team(u)]
    def tatk(e,u,q,m,f,sig): return 1+q.a/100 if not sig and m.ran else 1
@A('tianfeng','직언','直言','체력이 {x}% 아래로 떨어진 동료를 물러나게 해요. {T}초 동안 받는 피해가 {d}% 줄어요. 동료마다 한 번이에요.',d=45,T=4,x=45)
class _:
    def mlow(e,u,q,m,s): e.say(u,m); e.buff(m,q.T,dr=1-q.d/100); e.flee(m,q.T)
@A('jushou','지구전','持久戰','싸움이 {t}초를 넘기면 우리 편 모두가 받는 피해가 {d}% 줄어요.',d=12,t=14)
class _:
    def tdfn(e,u,q,m,s,sig): return 1-q.d/100 if e.t>=q.t else 1
    def tick(e,u,q):
        if not u.once and e.t>=q.t: u.once=1; e.say(u)
@A('huaxiong','사수관','汜水關','체력이 {x}% 넘게 남은 적에게 {a}% 더 아프게 쳐요.',a=46,x=60)
class _:
    def atk(e,u,q,f,sig): 
        if f.hp<=f.max*q.x/100: return 1
        e.mark(u,f); return 1+q.a/100
    def pref(e,u,q,f): return -60 if f.hp>f.max*q.x/100 else 0
@A('xurong','변수 매복','汴水伏兵','치고 나면 늘 물러서서 적을 끌어들여요. {T}초 안에 되받아치는 공격이 {a}% 더 아프고, 적을 {s}초 굳혀요.',flag=dict(bait=1),a=50,s=0.8,T=3.5)
class _:
    def atk(e,u,q,f,sig): return 1+q.a/100 if not sig and u.act and u.act.get('cnt') else 1
    def hit(e,u,q,f,sig,d):
        if not sig and u.act and u.act.get('cnt'): e.mark(u,f); e.hold(f,q.s)
@A('zhangren','낙봉파','落鳳坡','적 가운데 지력이 가장 높은 장수를 노려, {a}% 더 아프게 쳐요.',a=60)
class _:
    def atk(e,u,q,f,sig): 
        if f is not max(e.foes(u),key=lambda o:o.g['intl'],default=None): return 1
        e.mark(u,f); return 1+q.a/100
    def pref(e,u,q,f): return -190 if f is max(e.foes(u),key=lambda o:o.g['intl']) else 0
@A('huangfusong','장사 화공','長社火攻','고유 기술에 맞은 적이 {T}초 동안 불타요. 우리 편은 불과 독에 {d}% 덜 다쳐요.',b=18,T=5,d=60)
class _:
    def start(e,u,q):
        for m in e.team(u): m.bk*=1-q.d/100
    def used(e,u,q,L):
        if L: e.say(u,*L); [e.burn(f,q.b,q.T,u) for f in L]
# ── 외전 ─────────────────────────────────────────────
@A('menghuo','칠종칠금','七縱七擒','굳거나 비틀거려도 절반 만에 일어나고, 그때마다 체력을 {h}% 채워요. 일곱 번까지예요.',flag=dict(kl=.5),h=2.5)
class _:
    def held(e,u,q):
        if u.st<7 and e.t>=u.ct: u.st+=1; u.ct=e.t+.8; e.say(u); e.heal(u,q.h/100)
@A('zhurong','비도 회수','飛刀回收','고유 기술에 던진 비도가 되돌아오며, 맞은 적을 {p}% 위력으로 한 번 더 베어요.',p=36)
class _:
    def used(e,u,q,L):
        if L: e.later(1.,lambda:[(e.say(u,f),e.strike2(u,f,q.p/100)) for f in L if f.hp>0 and u.hp>0])
@A('huatuo','청낭서','靑囊書','쓰러질 뻔한 동료를 한 번 살려 체력 {h}%로 일으켜요.',flag=dict(one=1),h=7)
class _:
    def save(e,u,q,m,s):
        if u.once: return False
        u.once=1; m.hp=m.max*q.h/100; m.firm=m.inv=e.t+1.; e.say(u,m); return True
@A('simahui','인물 감정','水鏡知人','시작할 때 재주가 가장 뛰어난 동료를 알아보고, 그 동료의 공격력을 {a}% 올려요.',a=18)
class _:
    def start(e,u,q): m=max(e.mates(u) or [u],key=lambda m:max(m.g['war'],m.g['intl'])); e.say(u,m); e.buff(m,999,atk=1+q.a/100)
@A('huangyueying','목우유마','木牛流馬','가장 약해진 우리 편에게 목우가 붙어 1초마다 체력을 {h}% 날라요.',h=0.45)
class _:
    def start(e,u,q): e.say(u)
    def tick(e,u,q): m=min(e.team(u),key=lambda m:m.hp/m.max); e.heal(m,q.h/500); e.carry(u,m)
@A('zuoci','둔갑','遁甲','고유 기술에 맞는 순간 {p}%의 확률로 그림자만 남기고 사라져요.',p=60)
class _:
    def dfn(e,u,q,s,sig):
        if sig and e.rng.random()<q.p/100: u.firm=e.t+.05; e.say(u); return 0
        return 1
@A('guanlu','점후','占候','{n}초마다 앞일을 내다봐, 가장 약해진 우리 편이 다음에 맞을 공격 한 번의 피해를 {d}% 줄여요.',d=40,n=10)
class _:
    def tick(e,u,q):
        if e.t>=u.ct: u.ct=e.t+q.n; min(e.team(u),key=lambda m:m.hp/m.max).omen=1
    def tdfn(e,u,q,m,s,sig):
        if m.omen: m.omen=0; e.say(u,m); return 1-q.d/100
        return 1
@A('yuji','원혼','怨魂','쓰러져도 원혼이 남아 싸움이 끝날 때까지 떠돌아요. {n}초마다 자신을 쓰러뜨린 적에게 나타나 {s}초 굳히고 체력을 {p}% 깎아요. 그 적이 쓰러지면 다른 적을 찾아가요.',n=3,s=1,p=13)
class _:
    def last(e,u,q,s): e.say(u,s); u.ps['haunt'](e,u,q,s)
    def haunt(e,u,q,s):
        L=e.foes(u); f=s if s.hp>0 else L[0] if L else None
        if f: e.hold(f,q.s,1); e.wound(u,f,f.max*q.p/100); e.later(q.n,lambda:u.ps['haunt'](e,u,q,f))
# ── 동이 ─────────────────────────────────────────────
@A('dongcheon','환도성 재기','丸都再起','체력이 {x}% 아래로 떨어지면 한 번 물러나며 {h}%를 되찾고, 보호막 {s}%를 둘러요.',flag=dict(one=1),h=10,s=9,x=38)
class _:
    def low(e,u,q,s): e.say(u); e.heal(u,q.h/100); e.shield(u,q.s/100,8); e.flee(u,2.5)
@A('milu','결사대','決死隊','체력이 절반 아래인 동료에게 향한 고유 기술을 뛰어들어 대신 맞아요. {n}번까지, 피해는 {d}% 덜 받아요.',d=60,n=3)
class _:
    def soak(e,u,q,m,s,d,sig):
        if sig and m is not u and u.st<q.n and m.hp<.5*m.max and u.hp>.1*u.max: u.st+=1; m.firm=e.t+.05; e.say(u,m); u.hp=max(1,u.hp-d*(1-q.d/100)); return 0
        return d
@A('yuyu','거짓 항복','詐降','쓰러지는 순간 품은 칼로 자신을 쓰러뜨린 적을 찔러, 체력을 {p}% 깎아요.',p=28)
class _:
    def last(e,u,q,s): e.say(u,s); e.wound(u,s,s.max*q.p/100)
@A('eulpaso','진대법','賑貸法','{n}초마다 체력이 가장 넉넉한 우리 편이 가장 모자란 우리 편에게 {p}%를 나눠 줘요. 받는 쪽은 두 배로 받아요.',p=2,n=8)
class _:
    def tick(e,u,q):
        if e.t<u.ct: return
        T=e.team(u); hi=max(T,key=lambda m:m.hp/m.max); lo=min(T,key=lambda m:m.hp/m.max)
        if hi.hp/hi.max-lo.hp/lo.max>.12: u.ct=e.t+q.n; hi.hp-=hi.max*q.p/100; e.heal(lo,q.p/50); e.say(u,lo)
@A('seokuro','사도의 바람','沙道之風','기본 공격이 적을 크게 밀어내, {s}초 더 비틀거리게 해요.',flag=dict(shove=36),s=0.7)
class _:
    def hit(e,u,q,f,sig,d):
        if not sig: e.mark(u,f); e.hold(f,.46+q.s)
@A('goi','율령','律令','우리 편이 아무도 쓰러지지 않은 동안, 모두가 받는 피해가 {d}% 줄어요.',d=8)
class _:
    def start(e,u,q): e.say(u)
    def tdfn(e,u,q,m,s,sig): return 1-q.d/100 if e.full(u.side) else 1
@A('himiko','귀도','鬼道','{n}초마다 가장 약해진 우리 편의 약화와 화상, 중독을 씻고 체력을 {h}% 채워요.',h=3,n=6)
class _:
    def tick(e,u,q):
        if e.t>=u.ct+q.n: u.ct=e.t; m=min(e.team(u),key=lambda m:m.hp/m.max); m.weak=1.; m.wk_t=m.bn_t=0; e.heal(m,q.h/100); e.say(u,m)
# ── 시공 ─────────────────────────────────────────────
@A('eulji','거짓 후퇴','佯退','맞으면 물러나는 척해요. 쫓아온 적은 {T}초 동안 {a}% 더 아프게 맞아요.',a=50,T=3.5)
class _:
    def hurt(e,u,q,s,sig,d):
        if not sig and e.t>=u.ct and s.hp>0: u.ct=e.t+4.5; e.say(u,s); s.vul=e.t+q.T; s.vk=1+q.a/100; e.back(u,s)
@A('yangmanchun','안시성','安市城','보호막 {s}%를 두르고 시작해요. 깨져도 {n}초마다 다시 쌓아 올려요.',s=8,n=9)
class _:
    def start(e,u,q): e.shield(u,q.s/100,999); u.ct=99
    def tick(e,u,q):
        if u.shield<=0 and u.ct==99: u.ct=e.t+q.n
        if e.t>=u.ct: u.ct=99; e.say(u); e.shield(u,q.s/100,999)
@A('gyebaek','오천 결사','五千決死','둘레에 적이 우리 편보다 많거나 남은 수가 적보다 적으면, 공격력이 {a}% 오르고 받는 피해가 {d}% 줄어요.',a=38,d=25)
class _:
    def tick(e,u,q):
        if len(e.near(u,300))>1+sum(e.D(u,m)<300 for m in e.mates(u)) or e.count(u.side)<e.count(1-u.side):
            if e.t>u.ct: e.say(u)
            u.ct=e.t+2.; e.buff(u,.5,atk=1+q.a/100,dr=1-q.d/100,key='gb')
@A('kimyusin','화랑의 맹세','花郞世俗五戒','동료의 고유 기술이 맞으면 {T}초 동안 우리 편 모두의 공격력이 {a}% 올라요.',a=26,T=4)
class _:
    def sig(e,u,q,w,n):
        if w.side==u.side and n: e.say(u,w); [e.buff(m,q.T,atk=1+q.a/100,key='ky') for m in e.team(u)]
@A('gwanggaeto','영락대업','永樂大業','새로운 적을 처음 맞힐 때마다 공격력이 {a}%씩 올라 끝까지 남아요.',a=15)
class _:
    def hit(e,u,q,f,sig,d):
        if f.i not in u.met: u.met.add(f.i); e.say(u,f); e.buff(u,999,atk=1+q.a/100)
    def pref(e,u,q,f): return 0 if f.i in u.met else -90
@A('gangamchan','퇴로 차단','龜州大捷','물러나거나 피해 다니는 적의 발을 {v}% 묶고, {a}% 더 아프게 쳐요.',a=70,v=40)
class _:
    def atk(e,u,q,f,sig): 
        if not(f.plan and f.plan[0] in('retreat','kite','evade','breathe')) and e.t-f.hopt>=1.6: return 1
        e.mark(u,f); return 1+q.a/100
    def tick(e,u,q): [e.buff(f,.5,spd=1-q.v/100,key='gg') for f in e.near(u,420) if f.plan and f.plan[0] in('retreat','kite','evade')]
@A('yisunsin','필사즉생','必死則生','체력이 {x}% 아래로 떨어지면 {T}초 동안 받는 피해가 {d}% 줄고, 우리 편 모두의 공격력이 {a}% 올라요.',flag=dict(one=1),a=36,d=45,T=8,x=40)
class _:
    def low(e,u,q,s): e.say(u,end=e.t+q.T); e.buff(u,q.T,dr=1-q.d/100); [e.buff(m,q.T,atk=1+q.a/100) for m in e.team(u)]
@A('musashi','간합','間合','기본 공격을 {p}% 더 자주 피하고, 피한 뒤의 반격이 {a}% 더 아파요.',flag=dict(dod='p',cntk='a'),p=45,a=100)
class _:
    def ev(e,u,q,s): e.mark(u,s)
@A('yoshitsune','절벽길','鵯越','공격을 피하면 그대로 적의 등 뒤로 돌아가, 다음 공격이 {a}% 더 아파요.',flag=dict(dod=.08),a=150)
class _:
    def ev(e,u,q,s):
        x=s.x-s.f*82
        if e.D(u,s)<200 and e.F.free(x,s.y) and e.F.line(u.x,u.y,x,s.y): e.say(u,s); u.x,u.y=x,s.y; u.nb=min(u.nb,e.t+.1); u.next=1+q.a/100; u.tgt=s; u.tt=e.t+2
@A('kenshin','차륜진','車懸','우리 편이 같은 적을 이어서 치면, 세 번째 공격마다 {a}% 더 아파요.',a=36)
class _:
    def tatk(e,u,q,m,f,sig):
        n,t0=f.whl; n=n+1 if e.t-t0<4 else 1; f.whl=(n,e.t)
        if n%3==0: e.say(u,f); return 1+q.a/100
        return 1
@A('shingen','풍림화산','風林火山','체력이 절반 넘게 남았을 때는 불처럼 공격력이 {a}% 오르고, 절반 아래에서는 산처럼 받는 피해가 {d}% 줄어요.',a=11,d=23,x=50)
class _:
    def atk(e,u,q,f,sig): return 1+q.a/100 if u.hp>.5*u.max else 1
    def dfn(e,u,q,s,sig): return 1-q.d/100 if u.hp<=.5*u.max else 1
    def low(e,u,q,s): e.say(u)
@A('yukimura','최후의 돌격','赤備突擊','체력이 {x}% 아래로 떨어지면 {T}초 동안 적 대표에게 돌진해요. 공격력이 {a}%, 이동 속도가 {v}% 오르고 고유 기술이 바로 차요.',flag=dict(one=1),a=25,v=40,T=7,x=45)
class _:
    def low(e,u,q,s): f=max(e.foes(u),key=lambda f:f.g['war']); e.say(u,f,end=e.t+q.T); u.firm=e.t+q.T; u.brave=1; u.tgt=f; u.tt=e.t+q.T; u.cd=min(u.cd,e.t); e.buff(u,q.T,atk=1+q.a/100,spd=1+q.v/100)
# ── 특기 열둘: 고유 패시브가 없는 별 1·2 장수가 3성이 되면 얻어요 ──────────
@B('charge','앞장서기','先驅','싸움이 시작되고 {T}초 동안 공격력이 {a}% 올라요.',a=20,T=10)
class _:
    def start(e,u,q): e.say(u); e.buff(u,q.T,atk=1+q.a/100)
@B('cavalry','내달려 치기','馳突','달려가서 치는 공격이 {a}% 더 아파요.',a=25)
class _:
    def atk(e,u,q,f,sig):
        if sig or not u.ran: return 1
        e.mark(u,f); return 1+q.a/100
@B('archery','과녁 맞히기','正中','떨어져 있는 적에게 {a}% 더 아프게 쏴요.',a=10)
class _:
    def atk(e,u,q,f,sig): return 1+q.a/100 if e.D(u,f)>240 else 1
    def start(e,u,q): e.say(u)
@B('navy','물살 타기','順流','공격을 피하면 다음 공격이 {a}% 더 아파요.',a=60)
class _:
    def ev(e,u,q,s): u.next=1+q.a/100; e.mark(u,s)
@B('fire','불씨','火種','고유 기술에 맞은 적이 {T}초 동안 불타요.',b=6,T=4)
class _:
    def used(e,u,q,L):
        for f in L: e.burn(f,q.b,q.T,u)
        if L: e.say(u,*L)
@B('divine','한 수 앞','先着','고유 기술이 {c}% 빨리 차요.',c=10)
class _:
    def start(e,u,q): u.cdk*=1-q.c/100; u.cd*=1-q.c/100; e.say(u)
@B('fortify','보루','堡壘','싸움이 시작되면 우리 편 모두가 {T}초 동안 체력 {s}%만큼의 보호막을 둘러요.',s=6,T=12)
class _:
    def start(e,u,q): e.say(u); [e.shield(m,q.s/100,q.T) for m in e.team(u)]
@B('supply','군량 나누기','分糧','{T}초마다 가장 지친 우리 편의 체력을 {h}% 채워요.',h=2.5,T=6)
class _:
    def tick(e,u,q):
        if e.t>=u.ct: u.ct=e.t+q.T; m=min(e.team(u),key=lambda m:m.hp/m.max); e.heal(m,q.h/100); e.mark(u,m)
@B('virtue','덕망','德望','곁에 있는 동료의 공격력이 {a}% 올라요.',a=5)
class _:
    def start(e,u,q): e.say(u); [e.buff(m,999,atk=1+q.a/100) for m in e.mates(u) or [u]]
@B('fame','위명','威名','싸움이 시작되면 가장 용맹한 적의 공격력이 {T}초 동안 {w}% 떨어져요.',w=20,T=12)
class _:
    def start(e,u,q):
        L=e.foes(u)
        if L: f=max(L,key=lambda f:f.g['war']); e.say(u,f); e.weak(f,1-q.w/100,q.T)
@B('ambush','기습','奇襲','적마다 처음 치는 한 번은 {a}% 더 아파요.',a=60)
class _:
    def atk(e,u,q,f,sig): return 1 if f.i in u.met else 1+q.a/100
    def hit(e,u,q,f,sig,d):
        if f.i not in u.met: u.met.add(f.i); e.say(u,f)
@B('guard','버티기','固守','체력이 절반 아래로 떨어지면 받는 피해가 {d}% 줄어요.',d=14,x=50)
class _:
    def low(e,u,q,s): e.say(u)
    def dfn(e,u,q,s,sig): return 1-q.d/100 if u.hp<=.5*u.max else 1
