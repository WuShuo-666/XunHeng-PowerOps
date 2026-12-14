import csv
import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from ops.models import *
from ops.services import FIELDS, process_point, audit, load_model


class Command(BaseCommand):
    help = 'Create labelled demo users, ETT sources and maintenance scenarios without deleting existing data.'
    def add_arguments(self, parser):
        parser.add_argument('--data-dir', type=Path, default=settings.PROJECT_DIR / 'research' / 'ett' if not Path('/data/ett').is_dir() else Path('/data/ett'))

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEMO_MODE:
            raise CommandError('演示模式关闭，拒绝创建演示账户')
        if User.objects.filter(username='manager').exists():
            self.stdout.write('演示账户已存在，不覆盖用户修改。')
            return
        artifact = settings.ARTIFACT_ROOT / 'oil-v1'
        if not (artifact / 'results.json').is_file():
            raise CommandError('请先执行预定的油温预测实验')
        report = json.loads((artifact / 'results.json').read_text(encoding='utf-8'))
        a = Station.objects.create(name='北区配电站', code='ST-N01', location='演示园区 · 北区', description='模拟业务场景，公开数据映射')
        b = Station.objects.create(name='南区配电站', code='ST-S02', location='演示园区 · 南区', description='模拟业务场景，公开数据映射')
        users = {}
        for username, name, role, stations in [('admin', '系统管理员', 'admin', [a, b]),
            ('manager', '周明', 'manager', [a, b]), ('manager2', '陆文', 'manager', [b]),
            ('inspector', '陈宇', 'inspector', [a, b]), ('inspector2', '林佳', 'inspector', [b])]:
            user = User.objects.create_user(username=username, password='local-demo-only', display_name=name, role=role)
            user.stations.set(stations)
            users[username] = user
        for index, (station, name) in enumerate([(a, 'ETTh1'), (b, 'ETTh2')], start=1):
            device = Device.objects.create(station=station, code=f'TR-{index:03d}', name=f'{station.name[:2]} 1号变压器',
                installation_location=f'{station.name} · 1号变压器室',
                model_name='油浸式配电变压器（模拟档案）', commissioned_on='2023-06-01', responsible='周明',
                description=f'演示设备，与公开{name}序列为模拟映射，不代表原始采集设备。')
            path = options['data_dir'] / f'{name}.csv'
            checksum = hashlib.sha256(path.read_bytes()).hexdigest()
            source = DataSource.objects.create(device=device, name=f'{name} 公开小时序列', series_key=name,
                provenance='ETT作者公开数据；提交1d16c8f4f943005d613b5bc962e9eeb06058cf07；设备为模拟映射', checksum=checksum)
            rows = list(csv.DictReader(path.open(encoding='utf-8-sig')))
            Reading.objects.bulk_create([Reading(source=source, source_time=row['date'], **{f: float(row[f]) for f in FIELDS}) for row in rows], batch_size=1000)
            result = report['series'][name]
            if checksum != result['data_sha256']:
                raise CommandError(f'{name}.csv 与模型的训练数据校验值不一致')
            model_file = f'oil-v1/{name}.joblib'
            bundle = load_model(model_file, result['model_sha256'])
            model = ModelVersion.objects.create(station=station, name=f'{name} · 随机森林 v1', series_key=name,
                relative_path=model_file, checksum=result['model_sha256'],
                training_cutoff=bundle['training_cutoff'].replace('T', ' '), metrics=result,
                parameters=report['chosen_parameters'], is_published=True, published_by=users['manager'], published_at=timezone.now())
            rule = AlertRule.objects.create(source=source, threshold=result['threshold'], version=1, created_by=users['manager'])
            predictions = list(csv.DictReader((artifact / f'{name}_test_predictions.csv').open(encoding='utf-8')))
            # A historical high-risk example for demonstration, separately from unbiased test metrics.
            match = next((p for p in predictions if float(p['random_forest']) > rule.threshold), predictions[240])
            target = datetime.fromisoformat(match['target_time'])
            source.cursor = (target - timedelta(hours=1)).strftime('%Y-%m-%d %H:%M:%S')
            source.save()
            recent = [p for p in predictions if p['target_time'] <= target.strftime('%Y-%m-%d %H:%M:%S')][-168:]
            Prediction.objects.bulk_create([Prediction(source=source, model=model, rule=rule, replay_batch=source.replay_batch,
                source_time=(datetime.fromisoformat(p['target_time']) - timedelta(hours=1)).strftime('%Y-%m-%d %H:%M:%S'),
                target_time=p['target_time'], value=float(p['random_forest']), threshold=rule.threshold) for p in recent], ignore_conflicts=True)
            process_point(source, source.cursor)
            for offset, label in [(-2, '例行外观与状态检查'), (0, '本周设备巡检'), (2, '运行趋势复查')]:
                InspectionTask.objects.create(device=device, title=label, assignee=users['inspector'],
                    due_date=timezone.localdate() + timedelta(days=offset),
                    checklist=['外观状态', '油位观察', '异常声响', '渗漏观察'], created_by=users['manager'])
            InspectionPlan.objects.create(device=device, title='每周例行巡检', assignee=users['inspector'], period_days=7,
                next_due=timezone.localdate() + timedelta(days=7), checklist=['外观状态', '油位观察', '异常声响', '渗漏观察'],
                created_by=users['manager'])
        audit(users['admin'], '初始化模拟演示场景', a, {'datasets': ['ETTh1', 'ETTh2']}, category='admin', station=a)
        self.stdout.write('演示数据已创建：2站房、2设备、5账户、34840条公开运行记录')
