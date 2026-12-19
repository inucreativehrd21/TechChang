import json
from datetime import date
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from community import samguk_evaluation as ev


class Command(BaseCommand):
    help = 'Report deterministic campaign and siege balance. Exit nonzero outside acceptance bands.'

    def add_arguments(self, parser):
        parser.add_argument('--samples',type=int,default=1000)
        parser.add_argument('--engine',type=int,choices=[7,8],default=8)
        parser.add_argument('--compare',choices=['v7'])
        parser.add_argument('--progress',action='store_true')

    def handle(self,samples,engine,compare,progress,**options):
        if samples<25:
            raise CommandError('Use at least 25 samples')
        size = max(10000, samples//25*25)
        report = dict(engine=engine,samples=samples,duels=size,**ev.duels(size,engine))
        report['equal_budget'] = report['T7']
        report['T7'] = ev.forts(size,engine)
        report['T5'] = ev.search(engine,min(500,samples))
        report.update(ev.stages(samples,engine,compare))
        report['T9'] = ev.compatibility()
        if progress:
            report['progress'] = ev.progress(min(100,samples))
        report['failed'] = ev.failures(report)
        path = Path('logs/samguk-balance')/f'{date.today()}-v{engine}.json'
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
        self.stdout.write(str(path))
        if report['failed']:
            raise CommandError(', '.join(report['failed']))
