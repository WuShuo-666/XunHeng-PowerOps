import csv
import hashlib
import io
import logging
import math
from datetime import datetime, timedelta
from functools import lru_cache

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from .models import (Device, InspectionTask, InspectionPlan, DataSource,
                     ModelVersion, AlertRule, Prediction, Alert, AlertEvidence, Audit)
from .constants import FIELDS


def require_role(user, *roles):
    if user.role not in roles:
        raise PermissionDenied('当前角色无权执行此操作')


def devices_for(user):
    qs = Device.objects.select_related('station')
    if user.role == 'admin':
        return qs
    if user.role == 'manager':
        return qs.filter(station__in=user.stations.all())
    assigned = dispatched_tasks().filter(assignee=user).values('device_id')
    return qs.filter(station__in=user.stations.all()).filter(Q(pk__in=assigned) | Q(orders__assignee=user)).distinct()


def dispatched_tasks():
    return InspectionTask.objects.exclude(status='draft').filter(cancelled_from_draft=False)


def business_devices_for(user):
    return devices_for(user) if user.role != 'admin' else Device.objects.none()


def validate_assignee(person, device):
    if not person.is_active or person.role != 'inspector' or not person.stations.filter(pk=device.station_id).exists():
        raise ValidationError({'assignee': '请选择该站房内处于启用状态的巡检人员'})


def active_device(device):
    if not device.is_active:
        raise ValidationError('设备已停用，不能创建新任务或预测提醒')


def audit(user, action, obj, detail=None, category='business', station=None):
    if station is None:
        station = getattr(obj, 'station', None) or getattr(getattr(obj, 'device', None), 'station', None)
        if station is None and getattr(obj, 'source', None):
            station = obj.source.device.station
    Audit.objects.create(actor=user, action=action, object_type=obj.__class__.__name__,
                         object_id=obj.pk, station=station, category=category, detail=detail or {})
    def invalidate():
        try:
            # Change the generation only after commit; no stale cache created mid-transaction.
            cache.set('power:dashboard-revision', timezone.now().timestamp(), None)
        except Exception:
            logging.getLogger(__name__).warning('工作台缓存失效通知失败', exc_info=True)
    transaction.on_commit(invalidate)


def source_time(value):
    try:
        parsed = datetime.strptime(str(value), '%Y-%m-%d %H:%M:%S')
        if parsed.minute or parsed.second:
            raise ValueError()
        return parsed.strftime('%Y-%m-%d %H:%M:%S')
    except ValueError:
        raise ValidationError('原始数据时间格式须为YYYY-MM-DD HH:00:00，不带时区')


def validate_checklist(value):
    if not isinstance(value, list) or not 1 <= len(value) <= 20:
        raise ValidationError({'checklist': '检查表需要1至20个项目'})
    if any(not isinstance(v, str) or not v.strip() or len(v) > 50 for v in value) or len(set(value)) != len(value):
        raise ValidationError({'checklist': '检查项须为不重复的非空文本，最多50字'})
    return value


@transaction.atomic
def generate_plan(plan, through=None):
    plan = InspectionPlan.objects.select_for_update().select_related('device').get(pk=plan.pk)
    if not plan.is_active or not plan.device.is_active:
        return 0
    validate_assignee(plan.assignee, plan.device)
    through = through or timezone.localdate()
    created = 0
    attempts = 0
    while plan.next_due <= through and attempts < 365:
        _, fresh = InspectionTask.objects.get_or_create(plan=plan, due_date=plan.next_due,
            defaults=dict(device=plan.device, title=plan.title, assignee=plan.assignee,
                          checklist=plan.checklist, created_by=plan.created_by))
        created += int(fresh)
        attempts += 1
        plan.next_due += timedelta(days=plan.period_days)
    plan.save(update_fields=['next_due'])
    return created


def inspect_import(data: bytes, source: DataSource):
    if len(data) > 4 * 1024 * 1024:
        raise ValidationError('CSV不能超过4MB')
    try:
        reader = csv.reader(io.StringIO(data.decode('utf-8-sig'), newline=''), strict=True)
        if next(reader, None) != ['date', *FIELDS]:
            raise ValidationError({'columns': ['CSV字段必须为date,HUFL,HULL,MUFL,MULL,LUFL,LULL,OT']})
        parsed, lines, errors, duplicates = {}, {}, [], 0
        count = 0
        while True:
            line = reader.line_num + 1
            row = next(reader, None)
            if row is None:
                break
            if not row:
                continue
            count += 1
            if count > 40000:
                raise ValidationError('单个文件不能超过40000行')
            try:
                if len(row) != len(FIELDS) + 1:
                    raise ValueError('列数不正确，应为8列')
                timestamp = source_time(row[0])
                values = []
                for field, raw in zip(FIELDS, row[1:]):
                    try:
                        number = float(raw)
                    except ValueError:
                        raise ValueError(f'{field} 必须填写数字')
                    if not math.isfinite(number):
                        raise ValueError(f'{field} 必须是有限数值')
                    values.append(number)
                if timestamp in parsed:
                    if tuple(values) != parsed[timestamp]:
                        raise ValueError('文件内同一时刻有不同数值')
                    duplicates += 1
                else:
                    parsed[timestamp] = tuple(values)
                    lines[timestamp] = line
            except (ValueError, ValidationError) as exc:
                error = 'date 应为 YYYY-MM-DD HH:00:00 整点时间' if isinstance(exc, ValidationError) else str(exc)
                errors.append({'line': line, 'error': error})
                if len(errors) >= 25:
                    break
    except UnicodeDecodeError:
        raise ValidationError('请上传UTF-8编码CSV')
    except csv.Error:
        raise ValidationError({'rows': [{'line': reader.line_num, 'error': 'CSV 格式错误，请检查引号和字段长度'}],
                               'detail': '预检查失败，未写入数据'})
    times = sorted(parsed)
    for start in range(0, len(times), 500):
        if len(errors) >= 25:
            break
        matching = source.readings.filter(source_time__in=times[start:start + 500])
        for timestamp, *values in matching.values_list('source_time', *FIELDS):
            if parsed.pop(timestamp) == tuple(values):
                duplicates += 1
            else:
                errors.append({'line': lines[timestamp], 'error': '同一时刻已有不同数值，不自动覆盖'})
                if len(errors) >= 25:
                    break
    if errors:
        raise ValidationError({'rows': sorted(errors, key=lambda e: e['line']),
                               'detail': '预检查失败，未写入数据（最多展示25项错误）'})
    if not times:
        raise ValidationError('CSV没有数据行')
    # Include the adjacent stored points so appending a single row can reveal a gap.
    history = source.readings.values_list('source_time', flat=True)
    first = history.filter(source_time__lt=times[0]).last() or times[0]
    last = history.filter(source_time__gt=times[-1]).first() or times[-1]
    expected = (datetime.fromisoformat(last) - datetime.fromisoformat(first)) // timedelta(hours=1) + 1
    missing = expected - history.filter(source_time__range=(first, last)).count() - len(parsed)
    return parsed, duplicates, missing


def playback_cursor(source):
    return source.cursor or source.readings.values_list('source_time', flat=True).first()


def advance_window(source, steps):
    if isinstance(steps, str) and steps.isascii() and steps.isdecimal() and len(steps) <= 2:
        steps = int(steps)
    if type(steps) is not int or not 1 <= steps <= 24:
        raise ValidationError('回放步数必须是1至24的整数')
    cursor = playback_cursor(source)
    last = source.readings.values_list('source_time', flat=True).last()
    if not cursor or cursor >= last:
        raise ValidationError('已到数据末尾，可选择时间开始新回放')
    start = datetime.fromisoformat(cursor)
    hours = min(steps, (datetime.fromisoformat(last) - start) // timedelta(hours=1))
    window = [(start + timedelta(hours=i)).isoformat(' ') for i in range(1, hours + 1)]
    points = list(source.readings.filter(source_time__in=window).values_list('source_time', flat=True))
    return points, window[-1], hours, [t for t in window if t not in points]


@lru_cache(maxsize=8)
def load_model(relative_path, checksum):
    root = settings.ARTIFACT_ROOT.resolve()
    path = (root / relative_path).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValidationError('已登记模型文件不存在')
    if hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
        raise ValidationError('模型文件校验失败')
    # Only operators can register locally trained models; uploads never deserialize pickle.
    import joblib
    return joblib.load(path)


def add_alert(source, rule, kind, timestamp, target, value, prediction=None):
    if value <= rule.threshold:
        return None
    key = dict(source=source, rule=rule, replay_batch=source.replay_batch, kind=kind, source_time=timestamp)
    evidence = AlertEvidence.objects.filter(**key).first()
    if evidence:
        return evidence.alert
    event = Alert.objects.filter(source=source, rule=rule, replay_batch=source.replay_batch,
                                 kind=kind).exclude(status='closed').order_by('-id').first()
    if event:
        event.last_time = max(event.last_time, timestamp)
        event.peak_value = max(event.peak_value, value)
        event.value = value
        event.trigger_count += 1
        event.save()
    else:
        event = Alert.objects.create(source=source, rule=rule, kind=kind, replay_batch=source.replay_batch,
            first_time=timestamp, last_time=timestamp, value=value, peak_value=value,
            threshold=rule.threshold, prediction=prediction)
    AlertEvidence.objects.create(**key, target_time=target, value=value, alert=event)
    return event


def process_point(source, timestamp):
    """Caller holds the DataSource row lock, serializing all rules/cursor/evidence changes."""
    active_device(source.device)
    rule = AlertRule.objects.filter(source=source).order_by('-version').first()
    if not rule:
        raise ValidationError('请先配置演示提醒阈值')
    current = source.readings.filter(source_time=timestamp).first()
    if current is None:
        raise ValidationError('没有该时刻的观测值')
    observed = add_alert(source, rule, 'observed', timestamp, timestamp, current.OT)
    version = ModelVersion.objects.filter(station=source.device.station, series_key=source.series_key,
                                          is_published=True).order_by('-id').first()
    if not version:
        return {'prediction': None, 'reason': '没有已发布的匹配模型', 'observed_alert': observed.pk if observed else None}
    rows = list(source.readings.filter(source_time__lte=timestamp).order_by('-source_time')[:168])
    if len(rows) < 168:
        return {'prediction': None, 'reason': '连续历史不足168小时', 'observed_alert': observed.pk if observed else None}
    import pandas as pd
    from .forecasting import predict_next
    frame = pd.DataFrame([{'date': r.source_time, **{f: getattr(r, f) for f in FIELDS}} for r in reversed(rows)])
    frame['date'] = pd.to_datetime(frame['date'])
    try:
        bundle = load_model(version.relative_path, version.checksum)
        result = predict_next(frame.set_index('date'), bundle)
    except (ValueError, OSError, ValidationError) as exc:
        return {'prediction': None, 'reason': str(exc), 'observed_alert': observed.pk if observed else None}
    prediction, _ = Prediction.objects.get_or_create(source=source, model=version, rule=rule,
        replay_batch=source.replay_batch, source_time=timestamp,
        defaults=dict(target_time=result['target_time'], value=result['value'], threshold=rule.threshold))
    forecast = add_alert(source, rule, 'forecast', timestamp, prediction.target_time, prediction.value, prediction)
    return {'prediction': prediction.pk, 'value': prediction.value, 'target_time': prediction.target_time,
            'observed_alert': observed.pk if observed else None, 'forecast_alert': forecast.pk if forecast else None}
