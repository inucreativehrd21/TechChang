from functools import lru_cache
import hashlib
import json
import posixpath
import re

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import render
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.gzip import gzip_page
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from common.game_controls import enabled
from .. import (samguk, samguk_campaign as campaign, samguk_campaign_battle as rules, samguk_duel as duels, samguk_estate as estate,
                samguk_growth as growth, samguk_plaza as plaza, samguk_quests as quests)


def available(user):
    return user.is_authenticated and (user.is_staff or
        (enabled('SAMGUK_CAMPAIGN_ENABLED') and samguk.allowed(user)))


@lru_cache(maxsize=1)
def rulebook():
    """모두에게 같은 명부와 규칙표. 내용이 바뀌면 주소도 바뀌니 브라우저가 오래 간직해도 돼요."""
    body = json.dumps(dict(rules.client_rules(), growth=growth.client(), estate=estate.client(), quests=quests.catalog(),
                           duelSkills={name: text for name, (text, _) in duels.SKILLS.items()}, duelCost=duels.COST,
                           cardStages=campaign.CARD_STAGES), ensure_ascii=False, separators=(',', ':')).encode()
    return hashlib.sha256(body).hexdigest()[:12], body


@lru_cache(maxsize=1)
def scripts():
    """화면 모듈의 주소표. 정적 파일은 오래 간직되니, 모듈끼리 서로 부를 때도 버전이 붙은 주소를 쓰게 해요."""
    root = settings.BASE_DIR / 'static/samguk'
    names = [path.relative_to(root).as_posix() for folder in ('realm', 'field') for path in sorted((root/folder).glob('*.js'))]
    return {static(f'samguk/{name}'): f'{static(f"samguk/{name}")}?v={settings.SAMGUK_CODE_VERSION}' for name in names}


@lru_cache(maxsize=1)
def first_scripts():
    """첫 화면이 바로 쓰는 모듈의 주소. main.js 가 부르는 모듈을 끝까지 따라가요(import() 로 나중에 여는 화면은 빼요)."""
    root, found = settings.BASE_DIR / 'static/samguk', ['realm/main.js']
    for name in found:                                          # 새로 찾은 모듈이 뒤에 붙으면서 이어져요
        for ref in re.findall(r"(?:from|import)\s*'(\.[^']+)'", (root/name).read_text(encoding='utf-8')):
            path = posixpath.normpath(posixpath.join(posixpath.dirname(name), ref))
            if path not in found:
                found.append(path)
    return [scripts()[static(f'samguk/{name}')] for name in found]


@login_required
@never_cache
@require_GET
def home(request):
    if not available(request.user):
        raise Http404
    return render(request, 'community/samguk/realm.html', {
        'shell': 'base_mobile.html' if getattr(request, 'is_mobile', False) else 'base.html',
        'scripts': json.dumps({'imports': scripts()}), 'modules': first_scripts(), 'version': settings.SAMGUK_CODE_VERSION,
        'data': dict(assets=dict(field=static('samguk/field/'), realm=static('samguk/realm/'), rpg=static('samguk/rpg/'), v=settings.SAMGUK_ART_VERSION),
                     exit=reverse('community:games_index'), columns=reverse('community:explore')+'?kind=column', rules=reverse('community:samguk_campaign_rules', args=[rulebook()[0]]),
                     command=reverse('community:samguk_campaign_command'), chat=reverse('community:samguk_campaign_chat'),
                     chapterLimit=enabled('SAMGUK_CHAPTER_LIMIT'), world=campaign.world_enabled(),
                     feedbackReward=campaign.FEEDBACK_REWARD, feedbackLimit=campaign.FEEDBACK_LIMIT),
    })


@login_required
@gzip_page
@require_GET
def rules_json(request, tag):
    if not available(request.user):
        raise Http404
    now, body = rulebook()
    response = HttpResponse(body, content_type='application/json')
    response['Cache-Control'] = 'private, max-age=31536000, immutable' if tag == now else 'no-store'
    return response


def answer(work):
    """규칙 오류를 화면이 읽을 수 있는 응답으로 바꿔요."""
    try:
        return JsonResponse(work())
    except campaign.Conflict:
        return JsonResponse({'error': '다른 화면에서 변경됐어요. 최신 기록을 불러와요.'}, status=409)
    except samguk.GameError as error:
        return JsonResponse({'error': str(error)}, status=400)
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        return JsonResponse({'error': '요청을 읽을 수 없어요.'}, status=400)


def body_of(request):
    if request.content_type != 'application/json' or len(request.body) > 4096:
        raise samguk.GameError('요청 형식을 확인해 주세요.')
    data = json.loads(request.body)
    if not isinstance(data, dict):
        raise samguk.GameError('요청 형식을 확인해 주세요.')
    return data


@login_required
@never_cache
@require_POST
def command(request):
    if not available(request.user):
        raise Http404
    def work():
        data = body_of(request)
        if data.get('op') == 'feedback':
            from common.feedback import _over_limit
            campaign.feedback_text(data.get('value'))
            if _over_limit(request):
                raise samguk.GameError('한 시간에 보낼 수 있는 의견 수를 넘었어요. 잠시 뒤 다시 보내 주세요.')
        return campaign.execute(request.user, data)
    return answer(work)


@login_required
@never_cache
@require_http_methods(['GET', 'POST'])
def chat(request):
    """천하도 통합 채팅. GET ?after=번호 는 새 글만, POST 는 say·report·delete·mute."""
    if not available(request.user) or not campaign.world_enabled():
        raise Http404
    def work():
        if request.method == 'GET':
            after = request.GET.get('after', '0')
            return plaza.chat(request.user, int(after) if after.isdecimal() and len(after) < 16 else 0)
        data = body_of(request)
        if data.get('op') == 'say':
            return plaza.say(request.user, data.get('text'))
        return plaza.moderate(request.user, data.get('op'), data.get('id'))
    return answer(work)
