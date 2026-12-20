"""Opt-in v9. Registered passives and active orders, no random or wall-clock state."""
from collections import Counter

# officer, passive trigger, active pattern, passive name
_ROWS = """caocao 집중 후열봉쇄 군량 추적
simayi 후발 반전 은인
zhangliao 독전 지휘관돌격 팔백 기병
guojia 집중방어 양면책 선견
xunyu 후방 보급 유수
xiahoudun 피격 사수응징 척안
xiahouyuan 전환 원격돌파 급행
caoren 전열 성벽 성문
xuhuang 구조 해위 해위
zhanghe 교차 반대진 변진
dianwei 동열 쌍극 문지기
xuchu 호위 대표복수 호위
xunyou 전환 복제 기책
jiaxu 보복 함정 독계
dengai 빈길 후열침투 음평길
zhonghui 양익 포위 포위망
chengyu 삼열 요새 세 성
pangde 결사 배수 결사
caopi 계승 양도 계승
simashi 처치 군율 군율
haozhao 독전방어 파편 고성
liubei 구호 의형 의형
guanyu 정면 참격 위압
zhangfei 독전방어 포효 장판교
zhaoyun 구조 구출 구출
zhugeliang 빈칸 팔진 허실
machao 처치 관통 추격
huangzhong 조준 저격 시위
pangtong 교차 연환 연환
fazheng 구호 해위 보은
jiangwei 계승 북벌 계지
weiyan 고립 측습 험로
xushu 파벽 파진 간파
madai 잠복 지휘관돌격 잠복
guanping 협공 대표협공 협공
yanyan 약화 불굴 절개
wangping 수습 방진 수습
sunjian 파벽 공성 선등
sunce 처치 연격 파죽
sunquan 측면 결단 결단
zhouyu 집중 화공 순풍
luxun 집중방어 연소 유인
lumeng 잠복 후열봉쇄 백의
ganning 후열타 강탈 야습
taishici 전환 쌍시 쌍시
lusu 병종 동맹 동맹
huanggai 결사 고육 고육
lukang 정면 정화타 대치
zhoutai 호위 호위 상흔
chengpu 후순 선봉 역전
xusheng 빈길방어 가성 가성
dingfeng 궁격 단병 단병
zhugeke 중앙 제방 제방
lubu 고립 무쌍 독보
yuanshao 혼성 군기 문벌
dongzhuo 전열 철기 징발
zhangjiao 전원피격 낙뢰 태평
diaochan 다수피격 이간 틈새
chengong 단독엄호 매복 고립계
yanliang 승부 대표격 선봉장
wenchou 계승 추격 연진
gongsunzan 측면타 교차사격 백마궁
gaoshun 방패격 함진 함진
mateng 동열 양주 서량마
tianfeng 열세 직언 직언
jushou 지구 장계 장계
huaxiong 일기토 대표격 관문
xurong 보복 매복타 추병
zhangren 사수 사수응징 낙봉
huangfusong 화방 역화 소화
menghuo 적응 포박 재기
zhurong 조준 비도 비도 회수
huatuo 응급 마비산 응급 처치
simahui 천거 천거 천거
huangyueying 동열 목우 기관 수리
zuoci 약화 반사 환술
guanlu 예지 예고 점후
yuji 화방 부적 부적
dongcheon 수습 퇴로 퇴로
milu 구조 호위 결사대
yuyu 잠복 잠입 귀순
eulpaso 구호 진대 진대
seokuro 양익방어 파도 뱃길
goi 등급 율령 관등
himiko 정화 신탁 정화
eulji 집중방어 급류 거짓 후퇴
yangmanchun 방벽 성수 안시성
gyebaek 열위 결전 오천 결사
kimyusin 혼성 합동 화랑
gwanggaeto 개척 정복 개척
gangamchan 교대 차단 차단
yisunsin 양익방어 학익 유인
musashi 대결 이도 간합
yoshitsune 빈길 측습 절벽길
kenshin 세번째 차륜 차륜
shingen 풍림 풍화 풍림
yukimura 결사 돌격 붉은 갑옷"""
KITS = {code: (trigger, art, name) for code, trigger, art, name in
        (row.split(maxsplit=3) for row in _ROWS.splitlines())}


class Skills:
    def __init__(self, units, positions, roles, duel, hp, leaders, policies, limit, mode):
        self.units, self.pos, self.roles = units, positions, roles
        self.duel, self.maximum, self.limit = duel, hp, limit
        self.policy, self.mode = policies, mode
        self.leaders = []
        self.kits = [KITS.get(g['code']) if g and mode != 'off' else None for g in units]
        for side, leader in enumerate(leaders):
            group = [i for i in range(3*side,3*side+3) if hp[i]]
            if leader not in (-1,0,1,2) or policies[side] not in ('now','wait'):
                raise ValueError
            chosen = 3*side+leader
            self.leaders.append(chosen if chosen in group else next(
                (i for i in group if self.kits[i]), group[0] if group else -1))
        self.use_active = (mode=='full',mode in ('full','slot-off','slot-passive'))
        if mode=='slot-off':
            self.kits[self.leaders[0]]=None
        self.charge = [0]*6
        self.shield = [0]*6
        self.expires = [0]*6
        self.power = [1.]*6
        self.weak = [1.]*6
        self.counter = [0]*6
        self.seal = [0]*6
        self.debt = [0]*6
        self.last = [None]*6
        self.source = [None]*6
        self.strikes = Counter()
        self.seen = set()
        self.kills = set()
        self.dots = {}
        self.columns = [set() for _ in units]
        self.events = []
        self.immune, self.exposed, self.opening = set(), set(), set()

    def snapshot(self):
        events, self.events = self.events, []
        return dict(energy=self.charge.copy(), shield=self.shield.copy(), events=events)

    def absorb(self, j, dmg):
        block = min(dmg,self.shield[j])
        self.shield[j] -= block
        return dmg-block

    def extra(self, i, j, dmg, label):
        if not self.hp[j]:
            return
        dmg = self.absorb(j,round(dmg))
        self.hp[j] = max(0,self.hp[j]-dmg)
        self.hits.append(dict(src=i,dst=j,damage=dmg,base=dmg,factors={},effect=label))

    def finish(self, ended):
        for i,j in list(self.dots):
            damage, until = self.dots[i,j]
            if until > self.turn:
                continue
            self.extra(i,j,damage,'지속 피해')
            del self.dots[i,j]
        if ended or self.turn == self.limit or not all((any(self.hp[:3]),any(self.hp[3:]))):
            for j,dmg in enumerate(self.debt):
                if dmg:
                    self.extra(j,j,dmg,'유예 정산')
        for j,end in enumerate(self.expires):
            if end <= self.turn:
                self.shield[j] = 0

    def target(self, i, j, hp, turn):
        self.turn = turn
        self.original = j
        self.hp = hp
        self.active = False
        self.art = ''
        side = i//3
        if not self.use_active[side] or self.leaders[side]!=i or self.charge[i]!=100:
            return j
        foes = [k for k in range(3-3*side,6-3*side) if hp[k]]
        friends = [k for k in range(3*side,3*side+3) if hp[k]]
        art = self.kits[i][1] if self.kits[i] else '기본'
        rear = [k for k in foes if self.pos[k]>=3]
        chief = self.leaders[1-side]
        rep = self.duel['pair'][side]
        enemy = self.duel['pair'][1-side]
        if art in ('후열봉쇄','후열침투','측습','팔진'):
            j = max(rear or foes,key=lambda k:(self.charge[k],abs(self.pos[k]%3-self.pos[i]%3)))
        elif art in ('지휘관돌격','잠입','강탈') and chief in foes:
            j = chief
        elif art in ('대표격','돌격') and enemy in foes:
            j = enemy
        elif art in ('구출','대표복수','해위') and self.source[rep] in foes:
            j = self.source[rep]
        elif art == '대표협공' and self.last[rep] in foes:
            j = self.last[rep]
        elif art in ('포박','매복타','사수응징'):
            j = max(foes,key=lambda k:(self.strikes[k,i],self.roles[k]=='궁병'))
        elif art in ('저격','비도','북벌') and self.last[i] in foes:
            j = self.last[i]
        elif art in ('공성','파진','함진','이도'):
            j = max(foes,key=lambda k:(self.shield[k],self.roles[k]=='방패병',hp[k]))
        elif art == '원격돌파':
            j = max(foes,key=lambda k:abs(self.pos[k]%3-self.pos[i]%3))
        elif art in ('학익','교차사격'):
            j = min(foes,key=lambda k:abs(self.pos[k]%3-1))
        elif art == '반대진':
            j = next((k for k in foes if (self.pos[k]<3)!=(self.pos[self.last[i]]<3)),j)
        if self.policy[side]=='wait' and turn<self.limit:
            ready = hp[j]<=.55*self.maximum[j] or self.charge[chief]==100
            if art in ('보급','요새','목우','호위','의형','진대','성벽','마비산','구출'):
                ready = any(hp[k]<=.60*self.maximum[k] for k in friends)
            elif art == '참격':
                ready = hp[j]<=.4*self.maximum[j]
            elif art in ('신탁','반사','불굴'):
                ready = any(self.weak[k]<1 for k in friends)
            elif art == '반전':
                ready = self.charge[chief]<0
            if not ready:
                return self.original
        self.art = art
        self.active = True
        self.charge[i] = -1
        return j

    def passive(self,i,j,own,other,allies,foes):
        t,hp,pos = self.turn,self.hp,self.pos
        factor = 1.
        for k in allies+foes:
            kit = self.kits[k]
            if not kit or self.seal[k]>=t:
                continue
            p,_,name = kit
            attack = k//3 == i//3
            group = allies if attack else foes
            rep = self.duel['pair'][k//3]
            front = [x for x in group if pos[x]<3]
            cols = {pos[x]%3 for x in group}
            same = self.last[i]==j
            changed = self.last[i] is not None and not same
            first = (k,0) not in self.seen
            if attack:
                if k!=i or (k,t) in self.seen:
                    continue
                if p in ('집중','병종','세번째'):
                    n = sum(self.last[x]==j and (p!='병종' or self.roles[x]!=self.roles[i])
                            for x in group if x!=i)
                    ok = n >= (2 if p=='세번째' else 1)
                elif p in ('조준','대결'):
                    ok = same if p=='조준' else self.last[j]==i and same
                elif p in ('전환','교차'):
                    ok = changed
                elif p in ('계승','처치'):
                    ok = len(group)<3 if p=='계승' else i in self.kills
                elif p in ('결사','전원피격'):
                    ok = hp[i]*2<=self.maximum[i] if p=='결사' else all(hp[x]<self.maximum[x] for x in group)
                elif p in ('빈길','잠복','고립','독전','측면타'):
                    ok = {'빈길':pos[i]%3 not in [pos[x] for x in foes],
                          '잠복':self.source[i] is None and t>=2,
                          '고립':sum((pos[x]<3)==(pos[i]<3) for x in group)==1,
                          '독전':front==[i], '측면타':pos[i]%3!=1}[p]
                elif p in ('파벽','궁격','방패격','후열타'):
                    ok = {'파벽':self.shield[j]>0,'궁격':self.roles[j]=='궁병',
                          '방패격':self.roles[j]=='방패병','후열타':pos[j]>=3}[p]
                elif p in ('승부','일기토'):
                    ok = first and (rep==i and self.duel['winner']==i//3 if p=='승부'
                                    else self.duel['points'][i//3]>0 and pos[i]<3)
                elif p=='개척':
                    ok = pos[j]%3 not in self.columns[i]
                elif p=='후순':
                    ok = i%3==2
                elif p=='협공':
                    ok = rep!=i and self.last[rep]==j
                elif p=='다수피격':
                    ok = sum(self.strikes[x,i]>0 for x in foes)>=2
                elif p in ('피격','사수'):
                    ok = self.source[i] is not None and (p!='사수' or self.roles[self.source[i]]=='궁병')
                elif p=='풍림':
                    ok = t==2 and self.source[i] is None
                else:
                    continue
            else:
                if (k,t) in self.seen:
                    continue
                if p in ('호위','등급'):
                    ok = j==rep and j!=k and (p!='등급' or self.roles[k]!=self.roles[j])
                elif p in ('동열','후방'):
                    ok = k!=j and pos[k]%3==pos[j]%3
                elif p in ('구조','구호','수습','응급'):
                    ok = j!=k and (len(group)<3 if p=='수습' else hp[j]<=.65*self.maximum[j])
                elif p in ('삼열','양익','양익방어','중앙','측면','혼성','빈칸'):
                    ok = {'삼열':len(cols)==3,'양익':{0,2}<=cols,'양익방어':{0,2}<=cols,
                          '중앙':1 in [pos[x] for x in group],'측면':pos[j]%3!=1,
                          '혼성':len({self.roles[x] for x in group})==3,'빈칸':len(cols)<3}[p]
                elif p=='보복':
                    ok = k==j and same
                elif p in ('집중방어','교대','적응'):
                    ok = (self.last[i] is not None and not same if p=='교대' else
                          self.strikes[i,j]>0 if p=='적응' else any(self.last[x]==j for x in allies if x!=i))
                elif p in ('정화','약화','화방','천거'):
                    ok = (self.weak[j]<1 or own==1 or any(x==j for _,x in self.dots)) and first
                    if ok:
                        self.weak[j]=1.
                elif p=='단독엄호':
                    ok = front==[j]
                elif p=='열세':
                    ok = (own+1)%3==other
                elif p=='열위':
                    ok = len(group)<len(allies)
                elif p=='예지':
                    ok = pos[j]%3==pos[k]%3 and first
                elif p=='빈길방어':
                    ok = pos[j]>=3 and pos[j]%3 not in [pos[x] for x in front]
                elif k!=j:
                    continue
                else:
                    ok = {'정면':first and pos[j]<3,'전열':pos[j]<3,'독전방어':front==[j],
                          '지구':t>=3,'방벽':self.shield[j]>0,'후발':self.charge[self.leaders[i//3]]<0,
                          '풍림':t==2 and self.source[j] is not None}.get(p,False)
            if ok:
                if p=="응급" and first:
                    self.medic=j
                self.seen.update(((k,t),(k,0)))
                factor *= 1.09 if attack else .84 if p in ('정면','예지','정화','약화') else .91
                self.events.append(dict(src=k,dst=j,passive=name))
        return max(.75,factor)

    def cast(self,i,j,allies,foes,base):
        art,t,hp,pos = self.art,self.turn,self.hp,self.pos
        rep = self.duel['pair'][i//3]
        weak = min(allies,key=lambda x:hp[x]/self.maximum[x])
        guard = rep if rep in allies else weak
        front = [x for x in allies if pos[x]<3] or [i]
        cols = {pos[x]%3 for x in allies}
        near = [x for x in foes if x!=j and pos[x]//3==pos[j]//3 and abs(pos[x]-pos[j])==1]
        lost = 1-hp[i]/self.maximum[i]

        def wall(group,amount):
            for x in group:
                self.shield[x] = max(self.shield[x],round(base*amount/len(group)))
                self.expires[x] = t+1
                self.events.append(dict(src=i,dst=x,wall=self.shield[x]))

        def buff(group,pct):
            for x in group:
                self.power[x] = max(self.power[x],1+pct)

        def weaken(group,pct):
            for x in group:
                self.weak[x] = min(self.weak[x],1-pct)

        def spread(group,total):
            group = list(dict.fromkeys([j,*group]))
            return [(x,total/len(group)) for x in group]

        def cleanse(group):
            for x in group:
                self.weak[x]=1.
                self.seal[x]=0
                for key in list(self.dots):
                    if key[1]==x:
                        del self.dots[key]

        ratio = 1.35
        if art=='참격':
            ratio = 1.75 if hp[j]<=.4*self.maximum[j] else 1.32
        elif art=='비도':
            return [(j,.45),(j,.45),(j,.73 if self.last[i]==j else .45)]
        elif art in ('저격','파진','공성','이도'):
            shield = self.shield[j]
            self.shield[j] = 0 if art!='저격' else shield//2
            if art=='이도':
                return [(j,.45),(j,.95)]
            ratio = 1.55 if art=='저격' and self.last[i]==j else 1.2 if shield else 1.35
            if art=='파진' and shield:
                weaken([j],.22)
        elif art in ('화공','연격','관통','쌍극','무쌍','고육'):
            if art=='관통':
                near = [x for x in foes if x!=j and pos[x]%3==pos[j]%3]
            if art=='연격' and hp[j]>base:
                near = []
            if art=='고육':
                self.extra(i,i,min(hp[i]-1,hp[i]*.12),'고육')
                near = [x for x in foes if x!=j]
            if art=='무쌍':
                self.shield[i]=0
                self.exposed.add(i)
            if art=='쌍극' and not near:
                return [(j,.72),(j,.72)]
            if near:
                total = 1.8 if art in ('무쌍','고육') else 1.62
                return [(j,1.)]+[(x,(total-1)/len(near)) for x in near]
        elif art in ('연소','함정','역화'):
            if art=='역화':
                cleanse(allies)
            self.dots[i,j] = (round(base*(.50 if art=='연소' else .28)),min(t+1,self.limit))
            ratio = 1.0 if art=='연소' else 1.15
        elif art in ('포위','군율','낙뢰','정복','선봉','차륜','연환','차단','급류','매복타'):
            group = [x for x in foes if self.last[x] in allies]
            if art in ('선봉','차륜'):
                group = [self.last[x] for x in allies if self.last[x] in foes]
            elif art=='정복':
                group = [x for x in foes if pos[x]%3 in self.columns[i]]
            elif art=='연환':
                group = [x for x in foes if self.strikes[i,x]]
            elif art=='매복타':
                group = [x for x in foes if self.strikes[x,i]]
            elif art=='낙뢰':
                group = foes[:sum(hp[x]<self.maximum[x] for x in allies)]
            elif art=='급류':
                group = [x for x in foes if any(self.strikes[x,y]>=2 for y in allies)]
                weaken(group,.10)
            elif art=='차단':
                group = [x for x in foes if len(self.columns[x])>1]
            elif art=='군율' and len({self.last[x] for x in allies})==1:
                return [(j,1.57)]
            return spread(group,1.60 if any(x!=j for x in group) else 1.29)
        elif art in ('쌍시','파도'):
            order = sorted(foes,key=lambda x:pos[x]%3)
            if len(order)>1:
                return [(order[0],.8),(order[-1],.8)]
            ratio=1.28
        elif art in ('학익','교차사격'):
            if {0,2}<=cols and pos[j]%3==1:
                return [(j,.8),(j,.8)]
            wall([weak],.35)
            ratio=1.
        elif art in ('배수','돌격','결전','잠입'):
            ratio = 1.28+.46*lost
            if art=='잠입':
                ratio = 1.62 if self.source[i] is None else 1.35
            if art!='결전':
                self.exposed.add(i)
        elif art in ('성벽','요새','보급','목우','호위','진대','장계','가성','방진','마비산','의형','예고','성수','부적'):
            targets = [weak]
            amount = 1.35
            if art in ('보급','성벽'):
                targets = front if art=='성벽' else [x for x in allies if pos[x]<3] or allies
                amount=1.55
            elif art=='가성':
                targets = [x for x in allies if pos[x]>=3] or [i]
            elif art in ('호위','예고'):
                targets = [guard] if art=='호위' else [x for x in allies if pos[x]%3==pos[i]%3]
                amount=1.58
            elif art in ('장계','방진'):
                targets = allies
                amount = min(1.65,.85+.16*t) if art=='장계' else 1.85-.15*len(allies)
            elif art=='성수':
                targets=[i]
                self.counter[i]=round(.35*base)
            elif art=='진대':
                amount+=.3*(max(hp[x]/self.maximum[x] for x in allies)-hp[weak]/self.maximum[weak])
            elif art=='목우':
                amount=1.55 if hp[weak]*2<=self.maximum[weak] else 1.32
            elif art=='마비산':
                self.debt=[0 if x in allies else d for x,d in enumerate(self.debt)]
            elif art=='의형':
                buff([x for x in allies if x!=weak],.18)
                amount=1.1
            elif art in ('요새','부적'):
                cleanse(targets)
                if art=='부적':
                    self.immune.add(weak)
            wall(targets,amount)
            # A defensive order should still exert pressure if its shield goes unused.
            strike = {'가성':.70,'장계':.55,'방진':.38,'예고':.40}.get(art)
            return [(j,strike)] if strike else []
        elif art in ('매복','파편','제방'):
            targets = front if art!='매복' else [weak]
            wall(targets,.9)
            for x in targets:
                self.counter[x]=round(.6*base/len(targets))
            return [(j,.36)] if art=='파편' else []
        elif art in ('신탁','동맹','율령','합동','군기','천거'):
            if art=='신탁':
                cleanse(allies)
            targets = [max(allies,key=lambda x:self.units[x]['war'])] if art=='천거' else allies
            bonus = .48 if art=='천거' else .22 if art=='신탁' else .28
            if art in ('합동','동맹'):
                bonus = .12+.07*len({self.roles[x] for x in allies})
            buff(targets,bonus)
            wall([guard if art=='율령' else weak],.66)
            strike = {'율령':.45,'천거':.40,'신탁':.36}.get(art)
            return [(j,strike)] if strike else []
        elif art in ('반전','풍화','퇴로','결단'):
            defense = {'반전':self.charge[self.leaders[j//3]]>=0,
                       '풍화':i in self.opening,'퇴로':not any(pos[x]<3 for x in allies),
                       '결단':len(allies)<=len(foes)}[art]
            if defense:
                wall(allies,1.0)
                ratio=.52
            else:
                ratio=1.57
        elif art in ('포효','양면책','포박','팔진','함진','단병','직언','이간','후열봉쇄'):
            group = [j]
            if art=='포효':
                group = [x for x in foes if pos[x]<3] or foes
            elif art in ('이간','양면책'):
                group = [j]+[x for x in foes if x!=j][:1]
            if art in ('이간','후열봉쇄','함진'):
                for x in group:
                    self.seal[x]=t+1
            weaken(group,.38/len(group))
            ratio=1.02
        elif art in ('불굴','반사','정화타','해위','구출'):
            if art=='반사':
                weaken([j],max(.12,1-self.weak[i]))
            if art=='정화타':
                self.power[j]=1.
            if art=='구출':
                wall([weak],.48)
            ratio=1.06 if art=='구출' else 1.5 if self.weak[i]<1 else 1.25
            cleanse([i if art in ('불굴','반사') else weak])
        elif art in ('복제','강탈','양도','철기'):
            if art=='철기':
                ratio+=min(.35,self.shield[i]/base)
                self.shield[i]=0
            else:
                buff([weak],max(.16,self.power[j]-1))
                if art=='강탈':
                    self.power[j]=1.
                ratio=1.21
        elif art=='기본':
            ratio=1.20
        else:
            special = {
                '지휘관돌격':self.charge[j]==100, '사수응징':self.roles[j]=='궁병',
                '원격돌파':self.last[i]!=j, '반대진':self.last[i]!=j,
                '대표복수':self.source[rep]==j,'후열침투':pos[j]>=3,
                '북벌':self.strikes[i,j]>=2,'측습':pos[i]%3!=1 and pos[j]>=3,
                '대표협공':self.last[rep]==j,'대표격':self.duel['winner']==i//3,
                '추격':j in self.kills,'양주':len(cols)<len(allies),
            }
            ratio=1.58 if special[art] else 1.29
        return [(j,ratio)]

    def resolve(self,i,j,hit,hp,hits,own,other,retaliated):
        self.hits = hits
        self.medic = None
        allies = [x for x in range(6) if hp[x] and x//3==i//3]
        foes = [x for x in range(6) if hp[x] and x//3!=i//3]
        multiplier = self.passive(i,j,own,other,allies,foes)
        if i in self.immune:
            self.immune.remove(i)
            self.weak[i]=1.
        multiplier *= self.weak[i]*self.power[i]
        self.weak[i]=self.power[i]=1.
        base=max(1,round(hit['damage']*multiplier))
        targets = [(j,1.)]
        if self.active:
            targets=self.cast(i,j,allies,foes,base)
            hit.update(skill=self.units[i]['artName'] or '분전',pattern=self.art)
            if not targets:
                dst=next((e['dst'] for e in reversed(self.events) if e.get('src')==i and 'wall' in e),i)
                hits.append(dict(hit,src=i,dst=dst,damage=0,aid=True))
        elif self.leaders[i//3]==i and self.use_active[i//3] and self.charge[i]>=0:
            self.charge[i]=min(100,self.charge[i]+50)
        for index,(x,ratio) in enumerate(targets):
            if not hp[x]:
                continue
            if x in self.exposed:
                ratio*=1.15
                self.exposed.remove(x)
            if self.turn==1:
                self.opening.add(x)
            dmg=self.absorb(x,round(base*ratio))
            if self.medic==x:
                self.debt[x]+=dmg//3
                dmg-=dmg//3
                self.medic=None
            hp[x]=max(0,hp[x]-dmg)
            if not hp[x]:
                self.kills.add(i)
            self.source[x]=i
            self.strikes[i,x]+=1
            self.columns[i].add(self.pos[x]%3)
            item=dict(hit,src=i,dst=x,damage=dmg)
            item['factors']=dict(hit['factors'])
            if multiplier!=1:
                item['factors']['상태']=round(multiplier,3)
            if ratio!=1:
                item['factors']['전법']=round(ratio,3)
            if index:
                item.pop('skill',None)
                item['effect']=self.art
            hits.append(item)
        if targets:
            self.last[i]=targets[0][0]
        for x in dict.fromkeys(x for x,_ in targets):
            if hp[x] and hp[i] and x not in retaliated and (self.counter[x] or (other==2 and self.pos[x]<3)):
                retaliated.add(x)
                amount=self.counter[x] or max(1,round(sum(h['damage'] for h in hits if h['src']==i and h['dst']==x)*self.units[x]['lead']/400))
                self.counter[x]=0
                self.extra(x,i,amount,'반격')
                hits[-1]['retaliation']=True
