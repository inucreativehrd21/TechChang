"""Read-only release checks for the account-bound campaign."""
import json
import re
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.migrations.recorder import MigrationRecorder

from common.game_controls import enabled, snapshot_scope
from community.models import (SamgukCampaign, SamgukCampaignEntry, SamgukFort,
                              SamgukGateRun, SamgukSiege)
from community.samguk_campaign import world_enabled
from community.samguk_campaign_battle import OFFICERS, START, STAGES, MISSIONS, STYLES, UNITS
from community.samguk_story import CHAPTERS
from community.samguk_legends import HIDDEN

MODELS = (SamgukCampaign, SamgukCampaignEntry, SamgukFort, SamgukSiege, SamgukGateRun)
REQUIRED = {('community','0064_samguk_campaign'), ('community','0065_samguk_world'), ('community','0066_samgukfort_custom_name'),
            ('common','0017_game_controls')}


class Command(BaseCommand):
    help = '삼국지 신규 전역의 배포 파일, 선택한 DB의 스키마와 공개 상태를 읽기 전용으로 확인해요.'

    def add_arguments(self, parser):
        parser.add_argument('--collected', action='store_true', help='수집된 정적 파일도 원본과 대조해요.')
        parser.add_argument('--database', action='store_true', help='현재 설정의 DB에서 테이블과 기능 설정을 읽어요.')
        parser.add_argument('--private', action='store_true', help='새 전역과 천하도의 공개 설정이 꺼졌는지 확인해요.')

    def handle(self, *args, **options):
        if options['private'] and not options['database']:
            raise CommandError('--private 옵션에는 --database가 필요해요.')
        source = Path(settings.BASE_DIR) / 'static'
        folder = source / 'samguk/rpg'
        files = {folder / name for name in (
            'rpg.js','rpg.css','account.js','world.js','world.css','world-map.js','arena.js',
            'catalog.json','sounds/CREDITS.txt','pc/LICENSE','fx/LICENSE','fx/NOTICE.md')}
        files.update(path for path in folder.rglob('*') if path.is_file())
        for path in folder.rglob('*.js'):
            # The bundled engines include example imports in block comments.
            code = re.sub(r'/\*.*?\*/', '', path.read_text(encoding='utf-8'), flags=re.S)
            for module in re.findall(r"""(?:from\s*|import\s*\(?\s*)['"](\.[^'"]+\.js)(?:\?[^'"]*)?['"]""", code):
                files.add((path.parent / module).resolve())
        files.update(folder / 'sounds' / (clip+'.wav') for clip in
                     'clash0 clash1 clash2 impact0 impact1 impact2 hoof0 hoof1 hoof2 loose sweep drop'.split())
        files.update(folder / 'story' / f'ch{i:02}.json' for i in range(1,21))
        files.update(source / 'samguk/officer' / size / (g['art']+'.webp')
                     for g in UNITS.values() for size in ('','160'))
        problems = []
        for path in sorted(files):
            if not path.is_relative_to(source):
                problems.append('정적 파일 경로를 확인해 주세요.')
                continue
            name = path.relative_to(source)
            if not path.is_file() or not path.stat().st_size:
                problems.append(f'원본 누락 {name}')
            elif options['collected']:
                target = Path(settings.STATIC_ROOT) / name
                if not target.is_file() or path.read_bytes()!=target.read_bytes():
                    problems.append(f'수집본 누락 또는 불일치 {name}')
        if len(OFFICERS)!=302+len(HIDDEN) or not set(START)<=OFFICERS.keys() or len(START)!=3:
            problems.append('초기 장수 또는 도감 구성을 확인해 주세요.')
        if not len(STAGES)==len(MISSIONS)==len(STYLES)==10*len(CHAPTERS)==200:
            problems.append('장별 전투와 임무, 일기토 규칙의 개수가 일치하지 않아요.')
        try:
            codes = json.loads((folder/'catalog.json').read_text(encoding='utf-8'))['codes']
            if len(codes)!=len(OFFICERS) or set(codes)!=OFFICERS.keys():
                problems.append('도감과 서버의 장수 코드가 달라요.')
        except (OSError, ValueError, KeyError, TypeError):
            problems.append('장수 도감 파일을 읽을 수 없어요.')
        if options['database']:
            missing = REQUIRED - set(MigrationRecorder(connection).applied_migrations())
            problems.extend('미반영 '+name for _,name in sorted(missing))
            tables = set(connection.introspection.table_names())
            with connection.cursor() as cursor:
                for model in MODELS:
                    table = model._meta.db_table
                    if table not in tables:
                        problems.append('테이블 누락 '+table)
                        continue
                    columns = {col.name for col in connection.introspection.get_table_description(cursor,table)}
                    for field in model._meta.local_fields:
                        if field.column not in columns:
                            problems.append(f'열 누락 {table}.{field.column}')
            if not missing:
                with snapshot_scope():
                    flags = {k:enabled(k) for k in ('SAMGUK_ENABLED','SAMGUK_CAMPAIGN_ENABLED','SAMGUK_WORLD_ENABLED',
                                                    'SAMGUK_CHAPTER_LIMIT','SAMGUK_BATTLE_V8')}
                    self.stdout.write(' · '.join(k+'='+str(int(v)) for k,v in flags.items()))
                    self.stdout.write('천하도 접근 가능' if world_enabled() else '천하도 비공개')
                    if options['private'] and (flags['SAMGUK_CAMPAIGN_ENABLED'] or flags['SAMGUK_WORLD_ENABLED']):
                        problems.append('전역 또는 천하도 공개 스위치가 켜져 있어요.')
        if problems:
            raise CommandError('\n'.join(problems))
        self.stdout.write(self.style.SUCCESS(f'전투 {len(STAGES)}개, 장수 {len(OFFICERS)}명, 정적 파일 {len(files)}개 점검 완료'))
        if not options['database']:
            self.stdout.write('DB와 공개 상태 검사는 생략했어요.')
        if not options['collected']:
            self.stdout.write('수집본 대조는 생략했어요.')
