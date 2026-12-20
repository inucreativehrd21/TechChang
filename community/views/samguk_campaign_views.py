import json

from django.contrib.auth.decorators import login_required
from django.http import Http404, JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from common.game_controls import enabled
from .. import samguk, samguk_campaign as campaign, samguk_campaign_battle as rules


def available(user):
    return user.is_authenticated and (user.is_staff or
        (enabled('SAMGUK_CAMPAIGN_ENABLED') and samguk.allowed(user)))


@login_required
@never_cache
@require_GET
def home(request):
    if not available(request.user):
        raise Http404
    return render(request, 'community/samguk/campaign.html', {
        'shell': 'base_mobile.html' if getattr(request, 'is_mobile', False) else 'base.html',
        'data': dict(**rules.client_rules(), roster=rules.OFFICERS, stages=rules.STAGES, team=rules.START,
                     tactics=rules.TACTICS, match=rules.MATCH, miss=rules.MISMATCH,
                     quests=campaign.quests.catalog(), chapterLimit=enabled('SAMGUK_CHAPTER_LIMIT'), engine=campaign.engine(),
                     kits=rules.KITS if campaign.engine()==9 else {},
                     duelSkills=rules.duels.SKILLS if campaign.engine()==9 else {},
                     duelCost=rules.duels.COST,
                     rewards=campaign.REWARDS, world=campaign.world_enabled(), cardStages=campaign.CARD_STAGES,
                     feedbackReward=campaign.FEEDBACK_REWARD, feedbackLimit=campaign.FEEDBACK_LIMIT,
                     account=reverse('community:samguk_campaign_command'))
    })


@login_required
@never_cache
@require_POST
def command(request):
    if not available(request.user):
        raise Http404
    if request.content_type != 'application/json' or len(request.body) > 4096:
        return JsonResponse({'error':'요청 형식을 확인해 주세요.'}, status=400)
    try:
        data = json.loads(request.body)
        if isinstance(data, dict) and data.get('op') == 'feedback':
            from common.feedback import _over_limit
            campaign.feedback_text(data.get('value'))
            if _over_limit(request):
                return JsonResponse({'error':'한 시간에 보낼 수 있는 의견 수를 넘었어요. 잠시 뒤 다시 보내 주세요.'}, status=429)
        return JsonResponse(campaign.execute(request.user, data))
    except campaign.Conflict:
        return JsonResponse({'error':'다른 화면에서 변경됐어요. 최신 기록을 불러와요.'}, status=409)
    except samguk.GameError as error:
        return JsonResponse({'error':str(error)}, status=400)
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        return JsonResponse({'error':'요청을 읽을 수 없어요.'}, status=400)
