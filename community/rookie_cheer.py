"""정식 판 응원(4시즌 개편, docs/rookie/rookie-season4-plan.md) — 혼자 와도 되고 받는 쪽에도 이득인 비동기 상호작용.

- 하루 3명까지, 같은 선수에게는 하루 한 번. 글은 쓰지 않고 정해진 문구(PHRASES)에서 고른다(관리 부담·실명 노출 없음).
- 보낸 쪽: +5 TP, 활동으로 친다(RookieLog earn/cheer → 출전·동결 판정). 받은 쪽: +2 TP(하루 5번까지)지만 활동은
  아니다(RookieLog cheer) — 쉬는 선수가 응원만으로 경기에 나가거나 동결이 풀리지 않게. 돌아왔을 때 쌓인 응원이 보인다.
- 스위치는 4시즌 개편과 같다(rookie_clock.next_rules).
"""
from __future__ import annotations

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from . import rookie as R
from .game_visibility import rookie_hidden

PHRASES = ('오늘도 한 타석 한 타석 응원해요', '다음 경기 기대할게요', '몸 관리 잘하고 와요',
           '같이 1군에서 만나요', '좋은 플레이 잘 봤어요', '라이벌로 인정해요')
DAILY, SEND_TP, GET_TP, GET_CAP = 3, 5, 2, 5


def enabled() -> bool:
    from . import rookie_clock as Clock
    return Clock.next_rules()


def sent_today(user) -> int:
    from .models import RookieCheer
    return RookieCheer.objects.filter(from_player__user=user, day=timezone.localdate()).count()


def form(viewer, target) -> dict | None:
    """선수 페이지의 응원 칸 — 보낼 수 없으면 None(로그인 전·내 선수·은퇴·스위치 꺼짐)."""
    if not (enabled() and getattr(viewer, 'is_authenticated', False)) or target.retired_at or target.user_id == viewer.id:
        return None
    me = R.current(viewer.id)
    if me is None:
        return None
    done = target.cheers_got.filter(from_player__user=viewer, day=timezone.localdate()).exists()
    return {'phrases': list(enumerate(PHRASES)), 'left': max(0, DAILY - sent_today(viewer)), 'done': done,
            'tp': SEND_TP}


def send(user, target_id: int, phrase) -> dict:
    from .models import RookieCheer, RookiePlayer
    if not enabled():
        raise R.GameError('응원은 다음 시즌부터 열려요.')
    try:
        phrase = int(phrase)
    except (TypeError, ValueError):
        phrase = -1
    if not 0 <= phrase < len(PHRASES):
        raise R.GameError('응원 문구를 다시 골라 주세요.')
    today = timezone.localdate()
    R.settled(user, today)
    mine = R.current(user.id)
    if mine is None:
        raise R.GameError(R.gone(user))
    with transaction.atomic():
        # 두 선수를 pk 순서로 잠가 서로 응원할 때 교착이 없게
        rows = {x.pk: x for x in RookiePlayer.objects.select_for_update().select_related('user')
                .filter(pk__in=sorted({mine.pk, int(target_id)})).order_by('pk')}
        me, target = rows.get(mine.pk), rows.get(int(target_id))
        if me is None or me.retired_at or me.user_id != user.id:
            raise R.GameError(R.gone(user))
        if (target is None or target.retired_at or not target.user.is_active or rookie_hidden(target.user)):
            raise R.GameError('응원할 수 없는 선수예요.')
        if target.user_id == user.id:
            raise R.GameError('내 선수에게는 응원을 보낼 수 없어요.')
        sent = RookieCheer.objects.filter(from_player__user=user, day=today)
        if sent.filter(to_player=target).exists():
            raise R.GameError('이 선수에게는 오늘 이미 응원했어요.')
        if sent.count() >= DAILY:
            raise R.GameError(f'응원은 하루 {DAILY}명까지 보낼 수 있어요.')
        RookieCheer.objects.create(from_player=me, to_player=target, phrase=phrase, day=today)
        got = max(0, min(SEND_TP, R.TP_MAX - me.tp))
        me.tp += got
        me.tp_earned += got
        me.last_active = today
        me.save(update_fields=['tp', 'tp_earned', 'last_active', 'updated_at'])
        R._log(me, 'earn', f'{target.name} 선수에게 응원 +{got} TP', tp=got, source='cheer', ref=str(target.pk), day=today)
        if target.cheers_got.filter(day=today).count() <= GET_CAP:
            gift = max(0, min(GET_TP, R.TP_MAX - target.tp))
            target.tp += gift
            target.tp_earned += gift
            target.save(update_fields=['tp', 'tp_earned', 'updated_at'])
            R._log(target, 'cheer', f'{me.name} 선수의 응원 “{PHRASES[phrase]}” +{gift} TP', tp=gift,
                   source='cheer', ref=str(me.pk), day=today)
    return {'tp': got, 'left': DAILY - sent.count(), 'name': target.name}


def inbox(p, days: int = 7, limit: int = 6) -> dict | None:
    """내 선수 화면의 '받은 응원' — 최근 days 일, 보낸 선수 이름·문구. 스위치가 꺼져 있거나 하나도 없으면 None."""
    if not enabled():
        return None
    rows = list(p.cheers_got.filter(day__gte=timezone.localdate() - timedelta(days=days - 1))
                .select_related('from_player').order_by('-created_at')[:limit])
    if not rows:
        return None
    return {'items': [{'pk': c.from_player_id, 'name': c.from_player.name, 'text': PHRASES[c.phrase], 'day': c.day}
                      for c in rows],
            'total': p.cheers_got.filter(day__gte=timezone.localdate() - timedelta(days=days - 1)).count()}
