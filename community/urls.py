
from django.urls import path, re_path
from .views import rookie_world_views
from .views import explore_views
from .views import samguk_views
from .views import samguk_campaign_views

# 실시간 게임 비활성화 (나중을 위해 파일은 유지)
# from .views import wordchain_views, tictactoe_views
from .views import map_views, rookie_lite_views, rookie_views, rookie_preview_views, rookie_extreme_views
from .views import base_views, question_views, answer_views, comment_views, profile_views, board_views, baseball_views, guestbook_views, game2048_views, minesweeper_views, portfolio_views

app_name = 'community'

urlpatterns = [
    path('explore/', explore_views.explore, name='explore'),
    path('my/', explore_views.reading_list, name='reading_list'),
    # base_views.py
    path('',
         base_views.index, name='index'),
    path('recent-answers/', base_views.recent_answers, name='recent_answers'),
    path('recent-comments/', base_views.recent_comments, name='recent_comments'),
    path('games/', base_views.games_index, name='games_index'),  # 게임센터 메인

    # 연재 칼럼(시리즈)
    path('series/', base_views.series_index, name='series_index'),
    path('map/', map_views.column_map, name='column_map'),   # 칼럼 지도(공개)
    re_path(r'^series/(?P<slug>[-\w]+)/$', base_views.series_detail, name='series_detail'),

    # question_views.py
    path('question/create/',
         question_views.question_create, name='question_create'),
    path('question/modify/<int:question_id>/',
         question_views.question_modify, name='question_modify'),
    path('question/delete/<int:question_id>/',
         question_views.question_delete, name='question_delete'),

    # answer_views.py
    path('answer/create/<int:question_id>/',
         answer_views.answer_create, name='answer_create'),
    path('answer/modify/<int:answer_id>/',
         answer_views.answer_modify, name='answer_modify'),
    path('answer/delete/<int:answer_id>/',
         answer_views.answer_delete, name='answer_delete'),

    # vote
    path('question/vote/<int:question_id>/', question_views.question_vote, name='question_vote'),
    path('question/pick/<int:question_id>/', question_views.question_operator_pick, name='question_operator_pick'),
    path('answer/vote/<int:answer_id>/', answer_views.answer_vote, name='answer_vote'),

    # comment_views.py - 비활성화 (답변을 댓글로 사용)
    # path('comment/create/question/<int:question_id>/', comment_views.comment_create_question, name='comment_create_question'),
    # path('comment/modify/question/<int:comment_id>/', comment_views.comment_modify_question, name='comment_modify_question'),
    # path('comment/delete/question/<int:comment_id>/', comment_views.comment_delete_question, name='comment_delete_question'),
    # path('comment/create/answer/<int:answer_id>/', comment_views.comment_create_answer, name='comment_create_answer'),
    # path('comment/modify/answer/<int:comment_id>/', comment_views.comment_modify_answer, name='comment_modify_answer'),
    # path('comment/delete/answer/<int:comment_id>/', comment_views.comment_delete_answer, name='comment_delete_answer'), 
    
    # profile_views.py
    path('profile/<int:user_id>/', profile_views.profile, name='profile'),
    path('profile/update/', profile_views.profile_update, name='profile_update'),
    path('profile/password-change/', profile_views.password_change, name='password_change'),

    # board_views.py - 커뮤니티 게시판
    path('board/', board_views.board_main, name='board_main'),
    path('board/<str:category_name>/', board_views.board_category, name='board_category'),

    # file download
    path('download/<int:question_id>/', base_views.download_file, name='download_file'),

    # ==================== 실시간 게임 비활성화 ====================
    # 끝말잇기 게임과 틱택토 게임은 WebSocket 실시간 통신이 필요하여 비활성화
    # 파일은 유지: community/views/wordchain_views.py, community/views/tictactoe_views.py
    # 재활성화 방법: 상단 import에서 wordchain_views, tictactoe_views 추가 후
    #               아래 URL 패턴 추가
    # =============================================================

    # baseball_views.py - 숫자야구 게임
    path('baseball/', baseball_views.baseball_start, name='baseball_start'),
    path('baseball/create/', baseball_views.baseball_create, name='baseball_create'),
    path('baseball/leaderboard/', baseball_views.baseball_leaderboard, name='baseball_leaderboard'),
    path('baseball/<int:game_id>/', baseball_views.baseball_play, name='baseball_play'),
    path('baseball/<int:game_id>/guess/', baseball_views.baseball_guess, name='baseball_guess'),
    path('baseball/<int:game_id>/update-time/', baseball_views.baseball_update_time, name='baseball_update_time'),
    path('baseball/<int:game_id>/giveup/', baseball_views.baseball_giveup, name='baseball_giveup'),
    
    # guestbook_views.py - 방명록
    path('guestbook/', guestbook_views.guestbook_list, name='guestbook_list'),
    path('guestbook/create/', guestbook_views.guestbook_create, name='guestbook_create'),
    path('guestbook/delete/<int:entry_id>/', guestbook_views.guestbook_delete, name='guestbook_delete'),

    # game2048_views.py - 2048 게임
    path('2048/', game2048_views.game2048_start, name='game2048_start'),
    path('2048/create/', game2048_views.game2048_create, name='game2048_create'),
    path('2048/leaderboard/', game2048_views.game2048_leaderboard, name='game2048_leaderboard'),
    path('2048/<int:game_id>/', game2048_views.game2048_play, name='game2048_play'),
    path('2048/<int:game_id>/move/', game2048_views.game2048_move, name='game2048_move'),
    path('2048/<int:game_id>/check-inactivity/', game2048_views.game2048_check_inactivity, name='game2048_check_inactivity'),
    path('2048/<int:game_id>/restart/', game2048_views.game2048_restart, name='game2048_restart'),
    path('2048/<int:game_id>/submit/', game2048_views.game2048_submit_final, name='game2048_submit_final'),

    # minesweeper_views.py - 지뢰찾기 게임
    path('minesweeper/', minesweeper_views.minesweeper_start, name='minesweeper_start'),
    path('minesweeper/create/', minesweeper_views.minesweeper_create, name='minesweeper_create'),
    path('minesweeper/<int:game_id>/', minesweeper_views.minesweeper_play, name='minesweeper_play'),
    path('minesweeper/<int:game_id>/reveal/', minesweeper_views.minesweeper_reveal, name='minesweeper_reveal'),
    path('minesweeper/<int:game_id>/flag/', minesweeper_views.minesweeper_flag, name='minesweeper_flag'),
    path('minesweeper/<int:game_id>/update-time/', minesweeper_views.minesweeper_update_time, name='minesweeper_update_time'),
    path('minesweeper/leaderboard/', minesweeper_views.minesweeper_leaderboard, name='minesweeper_leaderboard'),

    # rookie_views.py - 야구선수 키우기(사이트 활동으로 키우는 성장 게임, 규칙 community/rookie.py)
    path('rookie/', rookie_views.rookie_home, name='rookie_home'),
    path('rookie/preview/', rookie_preview_views.rookie_preview, name='rookie_preview'),
    path('rookie/story/', rookie_views.rookie_story_reply, name='rookie_story_reply'),
    path('rookie/create/', rookie_views.rookie_create, name='rookie_create'),
    path('rookie/train/', rookie_views.rookie_train, name='rookie_train'),
    path('rookie/awaken/', rookie_views.rookie_awaken, name='rookie_awaken'),     # 각성(다섯 능력이 모두 한계일 때)
    path('rookie/test/', rookie_views.rookie_test, name='rookie_test'),
    path('rookie/apply/', rookie_views.rookie_apply, name='rookie_apply'),         # 진학 지원
    path('rookie/decide/', rookie_views.rookie_decide, name='rookie_decide'),      # 드래프트 뒤 진로
    path('rookie/retire/', rookie_views.rookie_retire, name='rookie_retire'),
    path('rookie/season-choice/', rookie_views.rookie_season_choice, name='rookie_season_choice'),   # 시즌 개막 전 계속·새 출발
    path('rookie/ranking/', rookie_views.rookie_ranking, name='rookie_ranking'),   # 예전 주소 → 리그
    path('rookie/league/', rookie_views.rookie_league, name='rookie_league'),
    path('rookie/world/', rookie_world_views.world_hub, name='rookie_world'),
    path('rookie/report/', rookie_views.rookie_report, name='rookie_report'),
    path('rookie/awards/', rookie_views.rookie_awards, name='rookie_awards'),
    path('rookie/records/', rookie_views.rookie_records, name='rookie_records'),
    path('rookie/p/<int:pk>/', rookie_views.rookie_player, name='rookie_player'),
    path('rookie/p/<int:pk>/cheer/', rookie_views.rookie_cheer, name='rookie_cheer'),                     # 응원(4시즌)
    path('rookie/p/<int:pk>/card/', rookie_views.rookie_card, name='rookie_card'),                        # 은퇴 카드
    path('rookie/p/<int:pk>/card.png', rookie_views.rookie_card_png, name='rookie_card_png'),
    path('rookie/p/<int:pk>/og.png', rookie_views.rookie_card_png, {'kind': 'og'}, name='rookie_card_og'),
    path('rookie/p/<int:pk>/story.png', rookie_views.rookie_card_png, {'kind': 'story'}, name='rookie_card_story'),
    # samguk_views.py - 테크창 삼국지(매일 06:00 새 천하, 규칙 community/samguk_rules.py, 설계 docs/samguk/samguk-design.md)
    path('samguk/', samguk_views.home, name='samguk_home'),
    path('samguk/campaign/', samguk_campaign_views.home, name='samguk_campaign'),
    path('samguk/campaign/command/', samguk_campaign_views.command, name='samguk_campaign_command'),
    path('samguk/campaign/chat/', samguk_campaign_views.chat, name='samguk_campaign_chat'),
    path('samguk/campaign/rules/<slug:tag>.json', samguk_campaign_views.rules_json, name='samguk_campaign_rules'),
    path('samguk/faction/', samguk_views.choose_faction, name='samguk_faction'),
    path('samguk/start/', samguk_views.start, name='samguk_start'),
    path('samguk/act/', samguk_views.act, name='samguk_act'),
    path('samguk/quest/recruit/', samguk_views.legend_recruit, name='samguk_legend_recruit'),
    path('samguk/tutorial/', samguk_views.tutorial, name='samguk_tutorial'),
    path('samguk/tutorial/choice/', samguk_views.tutorial_choice, name='samguk_tutorial_choice'),
    path('samguk/tutorial/act/', samguk_views.tutorial_act, name='samguk_tutorial_act'),
    path('samguk/ranking/', samguk_views.ranking, name='samguk_ranking'),
    path('samguk/replay/<str:day>/', samguk_views.replay, name='samguk_replay'),
    path('samguk/codex/', samguk_views.codex, name='samguk_codex'),                 # 장수 도감(PC 전용)
    path('samguk/inn/', samguk_views.inn, name='samguk_inn'),                       # 객잔(PC 전용)
    path('samguk/inn/pick/', samguk_views.inn_pick, name='samguk_inn_pick'),
    path('samguk/manor/', samguk_views.manor, name='samguk_manor'),                 # 내 장원(PC 전용)
    path('samguk/manor/<int:pk>/', samguk_views.manor, name='samguk_manor_of'),     # 남의 장원 방문
    path('samguk/manor/do/', samguk_views.manor_post, name='samguk_manor_post'),
    # rookie_lite_views.py - 야구선수 키우기 라이트(한 판 30분 커리어 시뮬레이터, 규칙 community/rookie_lite.py)
    path('rookie/lite/', rookie_lite_views.lite_home, name='lite_home'),
    path('rookie/lite/world/', rookie_world_views.world_hub, {'edition': 'lite'}, name='lite_world'),
    path('rookie/extreme/lab/', rookie_extreme_views.preview, name='extreme_preview'),
    path('rookie/extreme/', rookie_lite_views.extreme_endpoint(rookie_lite_views.lite_home), name='extreme_home'),
    path('rookie/extreme/world/', rookie_lite_views.extreme_endpoint(rookie_world_views.world_hub), {'edition': 'extreme'}, name='extreme_world'),
    path('rookie/extreme/new/', rookie_lite_views.extreme_endpoint(rookie_lite_views.lite_new), name='extreme_new'),
    path('rookie/extreme/act/', rookie_lite_views.extreme_endpoint(rookie_lite_views.lite_act), name='extreme_act'),
    path('rookie/extreme/hall/', rookie_lite_views.extreme_endpoint(rookie_lite_views.lite_hall), name='extreme_hall'),
    path('rookie/extreme/today/', rookie_lite_views.extreme_endpoint(rookie_lite_views.lite_today), name='extreme_today'),
    path('rookie/extreme/cards/', rookie_lite_views.extreme_endpoint(rookie_lite_views.lite_cards), name='extreme_cards'),
    path('rookie/extreme/c/<int:pk>/', rookie_lite_views.extreme_endpoint(rookie_lite_views.lite_career), name='extreme_career'),
    path('rookie/extreme/c/<int:pk>/card/', rookie_lite_views.extreme_endpoint(rookie_lite_views.lite_card), name='extreme_card'),
    path('rookie/extreme/c/<int:pk>/card.png', rookie_lite_views.extreme_endpoint(rookie_lite_views.lite_card_png), name='extreme_card_png'),
    path('rookie/extreme/c/<int:pk>/og.png', rookie_lite_views.extreme_endpoint(rookie_lite_views.lite_card_png), {'kind': 'og'}, name='extreme_card_og'),
    path('rookie/extreme/c/<int:pk>/story.png', rookie_lite_views.extreme_endpoint(rookie_lite_views.lite_card_png), {'kind': 'story'}, name='extreme_card_story'),
    path('rookie/lite/new/', rookie_lite_views.lite_new, name='lite_new'),
    path('rookie/lite/act/', rookie_lite_views.lite_act, name='lite_act'),
    path('rookie/lite/hall/', rookie_lite_views.lite_hall, name='lite_hall'),
    path('rookie/lite/today/', rookie_lite_views.lite_today, name='lite_today'),
    path('rookie/lite/c/<int:pk>/', rookie_lite_views.lite_career, name='lite_career'),
    path('rookie/lite/c/<int:pk>/card/', rookie_lite_views.lite_card, name='lite_card'),
    path('rookie/lite/c/<int:pk>/card.png', rookie_lite_views.lite_card_png, name='lite_card_png'),        # 저장·SNS(1080×1350)
    path('rookie/lite/c/<int:pk>/og.png', rookie_lite_views.lite_card_png, {'kind': 'og'}, name='lite_card_og'),   # 링크 미리보기
    path('rookie/lite/c/<int:pk>/story.png', rookie_lite_views.lite_card_png, {'kind': 'story'}, name='lite_card_story'),   # 인스타 스토리
    path('rookie/lite/cards/', rookie_lite_views.lite_cards, name='lite_cards'),

    # portfolio_views.py - 포트폴리오
    path('members/', portfolio_views.members_list, name='members_list'),
    path('portfolio/<int:user_id>/', portfolio_views.portfolio_view, name='portfolio_view'),
    path('portfolio/edit/', portfolio_views.portfolio_edit, name='portfolio_edit'),
    path('portfolio/request-publish/', portfolio_views.portfolio_request_publish, name='portfolio_request_publish'),
    path('portfolio/project/create/', portfolio_views.project_create, name='project_create'),
    path('portfolio/project/<int:project_id>/edit/', portfolio_views.project_edit, name='project_edit'),
    path('portfolio/project/<int:project_id>/delete/', portfolio_views.project_delete, name='project_delete'),
    path('portfolio/project/reorder/', portfolio_views.project_reorder, name='project_reorder'),

    # portfolio_views.py - 경력 사항
    path('portfolio/experience/create/', portfolio_views.experience_create, name='experience_create'),
    path('portfolio/experience/<int:experience_id>/edit/', portfolio_views.experience_edit, name='experience_edit'),
    path('portfolio/experience/<int:experience_id>/delete/', portfolio_views.experience_delete, name='experience_delete'),
    path('portfolio/experience/reorder/', portfolio_views.experience_reorder, name='experience_reorder'),

    # portfolio_views.py - 포트폴리오 컬렉션 (다중 포트폴리오)
    path('portfolios/', portfolio_views.portfolio_collection_list, name='portfolio_collection_list'),
    path('portfolios/create/', portfolio_views.portfolio_collection_create, name='portfolio_collection_create'),
    re_path(r'^portfolios/(?P<slug>[-\w가-힣]+)/$', portfolio_views.portfolio_collection_detail, name='portfolio_collection_detail'),
    re_path(r'^portfolios/(?P<slug>[-\w가-힣]+)/raw/$', portfolio_views.portfolio_collection_raw, name='portfolio_collection_raw'),
    re_path(r'^portfolios/(?P<slug>[-\w가-힣]+)/source/$', portfolio_views.portfolio_collection_source, name='portfolio_collection_source'),
    re_path(r'^portfolios/(?P<slug>[-\w가-힣]+)/coffee-chat/$', portfolio_views.portfolio_coffee_chat, name='portfolio_coffee_chat'),
    re_path(r'^portfolios/(?P<slug>[-\w가-힣]+)/asset/(?P<asset_id>\d+)/$', portfolio_views.portfolio_collection_asset, name='portfolio_collection_asset'),
    re_path(r'^portfolios/(?P<slug>[-\w가-힣]+)/asset/(?P<asset_id>\d+)/delete/$', portfolio_views.collection_asset_delete, name='collection_asset_delete'),
    re_path(r'^portfolios/(?P<slug>[-\w가-힣]+)/edit/$', portfolio_views.portfolio_collection_edit, name='portfolio_collection_edit'),
    re_path(r'^portfolios/(?P<slug>[-\w가-힣]+)/publish/$', portfolio_views.portfolio_collection_publish, name='portfolio_collection_publish'),
    re_path(r'^portfolios/(?P<slug>[-\w가-힣]+)/set-main/$', portfolio_views.portfolio_collection_set_main, name='portfolio_collection_set_main'),
    re_path(r'^portfolios/(?P<slug>[-\w가-힣]+)/delete/$', portfolio_views.portfolio_collection_delete, name='portfolio_collection_delete'),

    # 포트폴리오 컬렉션 - 프로젝트 CRUD
    re_path(r'^portfolios/(?P<slug>[-\w가-힣]+)/project/create/$', portfolio_views.collection_project_create, name='collection_project_create'),
    re_path(r'^portfolios/(?P<slug>[-\w가-힣]+)/project/(?P<project_id>\d+)/edit/$', portfolio_views.collection_project_edit, name='collection_project_edit'),
    re_path(r'^portfolios/(?P<slug>[-\w가-힣]+)/project/(?P<project_id>\d+)/delete/$', portfolio_views.collection_project_delete, name='collection_project_delete'),

    # 포트폴리오 컬렉션 - 경력 CRUD
    re_path(r'^portfolios/(?P<slug>[-\w가-힣]+)/experience/create/$', portfolio_views.collection_experience_create, name='collection_experience_create'),
    re_path(r'^portfolios/(?P<slug>[-\w가-힣]+)/experience/(?P<experience_id>\d+)/edit/$', portfolio_views.collection_experience_edit, name='collection_experience_edit'),
    re_path(r'^portfolios/(?P<slug>[-\w가-힣]+)/experience/(?P<experience_id>\d+)/delete/$', portfolio_views.collection_experience_delete, name='collection_experience_delete'),

    # *** IMPORTANT: 이 패턴은 맨 마지막에 위치해야 합니다! ***
    # <int:question_id>/ 패턴이 숫자로 시작하는 다른 URL들(2048 등)을 가로채지 않도록
    # 모든 구체적인 URL 패턴을 먼저 정의한 후, 마지막에 이 일반적인 패턴을 배치합니다.
    path('<int:question_id>/', base_views.detail, name='detail'),
]
