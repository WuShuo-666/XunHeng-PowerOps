import csv
import hashlib
import io
import json
import logging
import uuid
from datetime import date

from django.conf import settings
from django.core.cache import cache, caches
from django.db import transaction
from django.db.models import Avg, Count, F, Prefetch, Q
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from PIL import Image, UnidentifiedImageError
from rest_framework import mixins, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.tokens import RefreshToken, TokenError

from .models import *
from .serializers import (StationSerializer, UserSerializer, DeviceSerializer, PlanSerializer, TaskSerializer,
                         SourceSerializer, ModelSerializer, RuleSerializer, AlertSerializer, OrderSerializer, AuditSerializer)
from .services import (require_role, devices_for, business_devices_for, dispatched_tasks, validate_assignee, active_device,
                       audit, generate_plan, source_time, inspect_import, playback_cursor, advance_window, process_point, FIELDS)


logger = logging.getLogger(__name__)


class LoginThrottle(AnonRateThrottle):
    scope = 'login'
    cache = caches['throttle']


class LoginView(TokenObtainPairView):
    throttle_classes = [LoginThrottle]


@api_view(['GET'])
@permission_classes([AllowAny])
def health(request):
    from django.db import connection
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
    except Exception:
        return Response({'application': 'powerops', 'database': 'unavailable'}, status=503)
    return Response({'application': 'powerops', 'database': 'ok', 'demo': settings.DEMO_MODE})


@api_view(['GET'])
def me(request):
    return Response({'id': request.user.id, 'username': request.user.username, 'name': request.user.display_name,
                     'role': request.user.role, 'role_label': request.user.get_role_display(), 'demo': settings.DEMO_MODE,
                     'stations': list(request.user.stations.values('id', 'name'))})


@api_view(['POST'])
def logout(request):
    try:
        token = RefreshToken(request.data.get('refresh', ''))
        if str(token['user_id']) != str(request.user.pk):
            raise PermissionDenied('不能注销其他账号的会话')
        token.blacklist()
    except TokenError:
        pass
    return Response({'detail': '已退出'})


def note_required(data):
    raw = data.get('note')
    note = raw.strip() if isinstance(raw, str) else ''
    if not note or len(note) > 3000:
        raise ValidationError({'note': '请填写1至3000字的操作说明'})
    return note


def paginate(view, qs):
    page = view.paginate_queryset(qs)
    return view.get_paginated_response(view.get_serializer(page, many=True).data)


def visible_records(model, user):
    devices = business_devices_for(user)
    if model is Alert:
        return Alert.objects.filter(source__device__in=devices).select_related('source__device', 'prediction')
    records = model.objects.filter(device__in=devices).select_related('device', 'assignee')
    if user.role == 'inspector':
        records = records.filter(assignee=user)
        if model is InspectionTask:
            records = records.exclude(status='draft').filter(cancelled_from_draft=False)
    return records


def filter_records(records, params):
    """Lists and CSV exports share device, status and inclusive calendar-day filters."""
    is_alert = records.model is Alert
    if params.get('batch') == 'current':
        if is_alert:
            records = records.filter(replay_batch=F('source__replay_batch'))
        elif records.model is WorkOrder:
            records = records.filter(Q(alert__isnull=True) | Q(alert__replay_batch=F('alert__source__replay_batch')))
    if params.get('dispatchable') == '1' and records.model is InspectionTask:
        records = records.filter(status__in=['review', 'completed'], device__is_active=True)
    if device := params.get('device'):
        if not device.isascii() or not device.isdecimal() or len(device) > 19:
            raise ValidationError('设备编号必须是整数')
        field = 'source__device_id' if is_alert else 'device_id'
        records = records.filter(**{field: int(device)})
    if state := params.get('status'):
        if state not in dict(records.model.STATUS):
            raise ValidationError('记录状态无效')
        records = records.filter(status=state)

    start, end = params.get('date_from'), params.get('date_to')
    for value in (start, end):
        if value:
            try:
                if date.fromisoformat(value).isoformat() != value:
                    raise ValueError
            except ValueError:
                raise ValidationError('日期格式须为 YYYY-MM-DD')
    if start and end and start > end:
        raise ValidationError('开始日期不能晚于结束日期')
    # ETT timestamps are original, timezone-free strings. Tasks and orders use due dates.
    if start:
        records = records.filter(last_time__gte=start + ' 00:00:00') if is_alert else records.filter(due_date__gte=start)
    if end:
        records = records.filter(last_time__lte=end + ' 23:59:59') if is_alert else records.filter(due_date__lte=end)
    return records


class ReadCreateView(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    def filter_queryset(self, qs):
        qs = super().filter_queryset(qs)
        if qs.model in (InspectionTask, WorkOrder):
            return filter_records(qs, self.request.query_params)
        if self.request.query_params.get('device'):
            device = self.request.query_params['device']
            if not device.isdigit():
                raise ValidationError('设备编号必须是整数')
            if any(f.name == 'device' for f in qs.model._meta.fields):
                qs = qs.filter(device_id=device)
        return qs


def save_change(serializer):
    before = dict(type(serializer)(serializer.instance).data)
    obj = serializer.save()
    after = dict(type(serializer)(obj).data)
    changed = [key for key in after if before.get(key) != after[key]]
    return obj, {'before': {k: before.get(k) for k in changed}, 'after': {k: after[k] for k in changed}}


class StationView(ReadCreateView, mixins.UpdateModelMixin):
    serializer_class = StationSerializer
    def get_queryset(self):
        qs = Station.objects.all() if self.request.user.role == 'admin' else self.request.user.stations.all()
        return qs.order_by('id')
    def perform_create(self, serializer):
        require_role(self.request.user, 'admin')
        obj = serializer.save()
        audit(self.request.user, '新建站房', obj, category='admin', station=obj)
    @transaction.atomic
    def perform_update(self, serializer):
        require_role(self.request.user, 'admin')
        obj, change = save_change(serializer)
        audit(self.request.user, '更新站房', obj, change, category='admin', station=obj)


class UserView(ReadCreateView, mixins.UpdateModelMixin):
    serializer_class = UserSerializer
    def get_queryset(self):
        require_role(self.request.user, 'admin')
        return User.objects.filter(is_superuser=False).prefetch_related('stations').order_by('id')
    def perform_create(self, serializer):
        require_role(self.request.user, 'admin')
        obj = serializer.save()
        audit(self.request.user, '创建账号', obj, {'role': obj.role}, category='admin')
    @transaction.atomic
    def perform_update(self, serializer):
        require_role(self.request.user, 'admin')
        obj, change = save_change(serializer)
        audit(self.request.user, '修改账号授权', obj, change, category='admin')


@api_view(['GET'])
def people(request):
    qs = User.objects.filter(pk=request.user.pk)
    if request.user.role == 'manager':
        qs = User.objects.filter(is_active=True, role='inspector', stations__in=request.user.stations.all()).distinct()
    elif request.user.role == 'admin':
        qs = User.objects.filter(is_active=True, is_superuser=False)
    return Response(list(qs.values('id', 'display_name', 'role').order_by('id')))


class DeviceView(ReadCreateView, mixins.UpdateModelMixin):
    serializer_class = DeviceSerializer
    def get_queryset(self):
        qs = devices_for(self.request.user).select_related('data_source')
        if self.request.query_params.get('available_source') == '1':
            qs = qs.filter(is_active=True, data_source__isnull=True)
        if query := self.request.query_params.get('q'):
            qs = qs.filter(Q(name__icontains=query) | Q(code__icontains=query))
        if station := self.request.query_params.get('station'):
            if not station.isdigit():
                raise ValidationError('站房编号必须是整数')
            qs = qs.filter(station_id=station)
        return qs.order_by('code')
    def perform_create(self, serializer):
        require_role(self.request.user, 'admin')
        obj = serializer.save()
        audit(self.request.user, '创建设备档案', obj, category='admin')
    @transaction.atomic
    def perform_update(self, serializer):
        require_role(self.request.user, 'admin')
        if 'station' in serializer.validated_data and serializer.validated_data['station'] != serializer.instance.station:
            raise ValidationError('已有设备不直接跨站房迁移，以保留历史授权边界')
        obj, change = save_change(serializer)
        audit(self.request.user, '修改设备档案', obj, change, category='admin')


class PlanView(ReadCreateView, mixins.UpdateModelMixin):
    serializer_class = PlanSerializer
    def get_queryset(self):
        require_role(self.request.user, 'manager')
        return InspectionPlan.objects.filter(device__in=business_devices_for(self.request.user)).select_related('device', 'assignee').order_by('-id')
    def perform_create(self, serializer):
        require_role(self.request.user, 'manager')
        obj = serializer.save(created_by=self.request.user)
        audit(self.request.user, '创建巡检计划', obj)
    @transaction.atomic
    def perform_update(self, serializer):
        require_role(self.request.user, 'manager')
        obj, change = save_change(serializer)
        audit(self.request.user, '修改巡检计划', obj, change)
    @action(detail=True, methods=['post'])
    def generate(self, request, pk=None):
        plan = self.get_object()
        count = generate_plan(plan)
        audit(request.user, '生成到期巡检任务', plan, {'created': count})
        return Response({'created': count})


def with_history(qs):
    if qs.model is Alert:
        return qs.select_related('source__device', 'prediction__model', 'workorder')
    relation, model = ('submissions', TaskSubmission) if qs.model is InspectionTask else ('logs', WorkLog)
    return qs.prefetch_related(Prefetch(relation, queryset=model.objects.select_related('author').order_by('id')))


class TaskView(ReadCreateView):
    serializer_class = TaskSerializer
    def get_queryset(self):
        qs = visible_records(InspectionTask, self.request.user).order_by('-created_at', '-id')
        return with_history(qs) if self.action == 'list' else qs
    def perform_create(self, serializer):
        require_role(self.request.user, 'manager')
        obj = serializer.save(created_by=self.request.user)
        audit(self.request.user, '保存巡检草稿' if obj.status == 'draft' else '分派巡检任务', obj)
    @action(detail=True, methods=['post'], url_path='transition')
    @transaction.atomic
    def transition(self, request, pk=None):
        task = get_object_or_404(self.get_queryset().select_for_update(), pk=pk)
        action_name = request.data.get('action')
        old = task.status
        if action_name in ['start', 'submit']:
            require_role(request.user, 'inspector')
            if task.assignee_id != request.user.pk:
                raise PermissionDenied()
            if action_name == 'start' and old == 'assigned':
                task.status = 'running'
            elif action_name == 'submit' and old == 'running':
                checks = request.data.get('checks')
                if not isinstance(checks, dict) or set(checks) != set(task.checklist) or any(v not in ['pass', 'issue', 'na'] for v in checks.values()):
                    raise ValidationError({'checks': '请逐项填写全部检查结果：正常、发现问题或不适用'})
                note = note_required(request.data)
                TaskSubmission.objects.create(task=task, author=request.user, checks=checks, note=note)
                task.status = 'review'
            else:
                raise ValidationError('任务状态已变化，当前不能执行此操作')
        else:
            require_role(request.user, 'manager')
            note = note_required(request.data)
            if action_name == 'assign' and old == 'draft':
                active_device(task.device)
                validate_assignee(task.assignee, task.device)
                task.status = 'assigned'
            elif action_name == 'approve' and old == 'review':
                if task.assignee_id == request.user.pk:
                    raise PermissionDenied('不能自复核')
                task.status, task.completed_at = 'completed', timezone.now()
            elif action_name == 'return' and old == 'review':
                task.status = 'running'
            elif action_name == 'cancel' and old in ['draft', 'assigned', 'running']:
                task.cancelled_from_draft = old == 'draft'
                task.status = 'cancelled'
            else:
                raise ValidationError('该状态不能执行此操作')
            task.notes = note
        task.save()
        audit(request.user, f'巡检任务:{action_name}', task, {'from': old, 'to': task.status, 'note': request.data.get('note', '')})
        return Response(self.get_serializer(task).data)


class SourceView(ReadCreateView):
    serializer_class = SourceSerializer
    def get_queryset(self):
        qs = DataSource.objects.filter(device__in=business_devices_for(self.request.user)).select_related('device').order_by('id')
        return qs.annotate(reading_count=Count('readings')) if self.action == 'list' else qs
    def perform_create(self, serializer):
        require_role(self.request.user, 'manager')
        active_device(serializer.validated_data['device'])
        obj = serializer.save()
        audit(self.request.user, '登记数据来源', obj)

    @action(detail=True, methods=['post'], url_path='import')
    @transaction.atomic
    def import_csv(self, request, pk=None):
        require_role(request.user, 'manager')
        source = get_object_or_404(self.get_queryset().select_for_update(), pk=pk)
        file = request.FILES.get('file')
        if not file or not file.name.lower().endswith('.csv'):
            raise ValidationError('请选择CSV文件')
        data = file.read(4 * 1024 * 1024 + 1)
        rows, duplicates, missing = inspect_import(data, source)
        summary = {'rows_new': len(rows), 'rows_duplicate': duplicates, 'missing_hours': missing}
        if request.data.get('preview') == '1':
            return Response({**summary, 'preview': True})
        Reading.objects.bulk_create([Reading(source=source, source_time=t, **dict(zip(FIELDS, vals))) for t, vals in rows.items()], batch_size=1000)
        checksum = hashlib.sha256(data).hexdigest()
        ImportBatch.objects.create(source=source, actor=request.user, checksum=checksum, rows_added=len(rows), rows_duplicate=duplicates)
        source.revision += 1
        source.cursor = playback_cursor(source)
        source.save(update_fields=['revision', 'cursor'])
        audit(request.user, '导入运行数据', source, {'added': len(rows), 'duplicate': duplicates, 'sha256': checksum})
        return Response({**summary, 'preview': False})

    @action(detail=True, methods=['get'])
    def series(self, request, pk=None):
        source = self.get_object()
        cursor = playback_cursor(source)
        rule = AlertRule.objects.filter(source=source).order_by('-version').first()
        model = ModelVersion.objects.filter(station_id=source.device.station_id, series_key=source.series_key,
                                             is_published=True).order_by('-id').first()
        metadata = {'cursor': cursor, 'batch': source.replay_batch, 'scale': source.scale,
                    'threshold': rule.threshold if rule else None, 'rule': RuleSerializer(rule).data if rule else None,
                    'model_id': model.pk if model else None}
        if not cursor:
            return Response({**metadata, 'points': [], 'predictions': []})
        rows = list(source.readings.filter(source_time__lte=cursor).order_by('-source_time').values('source_time', *FIELDS)[:168])
        rows.reverse()
        floor = rows[0]['source_time'] if rows else cursor
        predictions = list(Prediction.objects.filter(source=source, model=model, rule=rule, replay_batch=source.replay_batch,
            target_time__gte=floor, source_time__lte=cursor).order_by('target_time').values('id', 'source_time', 'target_time', 'value', 'threshold', 'model_id'))
        return Response({**metadata, 'points': rows, 'predictions': predictions,
                         'bounds': {'first': source.readings.values_list('source_time', flat=True).first(),
                                    'last': source.readings.order_by('-source_time').values_list('source_time', flat=True).first()}})

    @action(detail=True, methods=['post'])
    @transaction.atomic
    def replay(self, request, pk=None):
        require_role(request.user, 'manager')
        source = get_object_or_404(self.get_queryset().select_for_update(), pk=pk)
        active_device(source.device)
        mode = request.data.get('mode', 'advance')
        hours, missing = 0, []
        if mode == 'seek':
            timestamp = source_time(request.data.get('time', ''))
            if not source.readings.filter(source_time=timestamp).exists():
                raise ValidationError('该回放时间不存在')
            source.replay_batch = uuid.uuid4().hex
            points, cursor = [timestamp], timestamp
        elif mode == 'advance':
            points, cursor, hours, missing = advance_window(source, request.data.get('steps', 1))
        elif mode == 'predict':
            cursor = playback_cursor(source)
            if not cursor:
                raise ValidationError('请先导入观测数据')
            points = [cursor]
        else:
            raise ValidationError('未知回放方式')
        results = []
        for timestamp in points:
            results.append(process_point(source, timestamp))
        source.cursor = cursor
        source.revision += 1
        source.save(update_fields=['cursor', 'replay_batch', 'revision'])
        progress = {'mode': mode, 'cursor': cursor, 'hours': hours, 'readings': len(points),
                    'missing': missing, 'batch': source.replay_batch}
        audit(request.user, '历史回放与预测', source, progress)
        return Response({**progress, 'results': results})


class ModelView(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = ModelSerializer
    def get_queryset(self):
        return ModelVersion.objects.filter(station_id__in=business_devices_for(self.request.user).values('station_id')).select_related('station').order_by('-id')
    @action(detail=True, methods=['post'])
    @transaction.atomic
    def publish(self, request, pk=None):
        require_role(request.user, 'manager')
        obj = self.get_object()
        Station.objects.select_for_update().get(pk=obj.station_id)
        from .services import load_model
        load_model(obj.relative_path, obj.checksum)
        versions = ModelVersion.objects.filter(station=obj.station, series_key=obj.series_key)
        if not versions.filter(pk=obj.pk, is_published=True).exists():
            sources = DataSource.objects.filter(device__station_id=obj.station_id, series_key=obj.series_key)
            for source in sources.select_for_update().order_by('id'):
                source.replay_batch = uuid.uuid4().hex
                source.save(update_fields=['replay_batch'])
        versions.update(is_published=False)
        obj.is_published, obj.published_by, obj.published_at = True, request.user, timezone.now()
        obj.save()
        audit(request.user, '发布预测模型', obj, {'version': obj.name}, station=obj.station)
        return Response(self.get_serializer(obj).data)


class RuleView(ReadCreateView):
    serializer_class = RuleSerializer
    def get_queryset(self):
        return AlertRule.objects.filter(source__device__in=business_devices_for(self.request.user)).select_related('source__device').order_by('-id')
    @transaction.atomic
    def perform_create(self, serializer):
        require_role(self.request.user, 'manager')
        source = DataSource.objects.select_for_update().get(pk=serializer.validated_data['source'].pk)
        active_device(source.device)
        last = AlertRule.objects.filter(source=source).order_by('-version').first()
        obj = serializer.save(created_by=self.request.user, version=(last.version + 1) if last else 1)
        source.replay_batch = uuid.uuid4().hex
        source.save(update_fields=['replay_batch'])
        audit(self.request.user, '更新演示提醒规则', obj, {
            'before': RuleSerializer(last).data if last else None, 'after': RuleSerializer(obj).data})


class AlertView(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = AlertSerializer
    def get_queryset(self):
        qs = visible_records(Alert, self.request.user).order_by('-id')
        return filter_records(with_history(qs) if self.action == 'list' else qs, self.request.query_params)
    @action(detail=True, methods=['post'])
    @transaction.atomic
    def transition(self, request, pk=None):
        require_role(request.user, 'manager')
        obj = get_object_or_404(self.get_queryset().select_for_update(), pk=pk)
        act = request.data.get('action')
        note = note_required(request.data)
        may_finish = (obj.status == 'confirmed' and not obj.source.device.is_active
                      and act in ('false_positive', 'no_action') and not hasattr(obj, 'workorder'))
        if obj.status != 'new' and not may_finish:
            raise ValidationError('当前提醒不能执行该操作，已派工请通过工单处理')
        if act == 'confirm':
            obj.status, obj.confirmed_by = 'confirmed', request.user
        elif act in ['false_positive', 'no_action']:
            obj.status, obj.resolution, obj.closed_at = 'closed', act, timezone.now()
        else:
            raise ValidationError('未知操作')
        previous = {'status': 'confirmed' if may_finish else 'new', 'note': obj.note}
        obj.note = note
        obj.save()
        audit(request.user, f'提醒:{act}', obj, {'note': note, 'before': previous, 'after': {'status': obj.status, 'note': note}})
        return Response(self.get_serializer(obj).data)

    @action(detail=True, methods=['post'])
    @transaction.atomic
    def observe(self, request, pk=None):
        require_role(request.user, 'inspector')
        alert = get_object_or_404(self.get_queryset().select_for_update(), pk=pk)
        if alert.status == 'closed':
            raise ValidationError('提醒已结束，无法补充观察')
        audit(request.user, '补充提醒观察', alert, {'note': note_required(request.data)})
        return Response({'detail': '观察结果已保存'}, status=201)

    @action(detail=True, methods=['get'])
    def observations(self, request, pk=None):
        alert = self.get_object()
        notes = Audit.objects.filter(object_type='Alert', object_id=alert.pk, action='补充提醒观察').select_related('actor')
        if request.user.role == 'inspector':
            notes = notes.filter(actor=request.user)
        return Response(AuditSerializer(notes.order_by('-id'), many=True).data)

    @action(detail=True, methods=['get'])
    def evidence(self, request, pk=None):
        obj = self.get_object()
        return Response(list(obj.evidence.order_by('-source_time').values('source_time', 'target_time', 'value', 'kind')[:200]))


class OrderView(ReadCreateView):
    serializer_class = OrderSerializer
    def get_queryset(self):
        qs = visible_records(WorkOrder, self.request.user).order_by('-created_at', '-id')
        return with_history(qs) if self.action == 'list' else qs
    @transaction.atomic
    def create(self, request, *args, **kwargs):
        require_role(request.user, 'manager')
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        request_id = data.pop('request_id', None)
        dispatch_key = None
        if alert := data.get('alert'):
            alert = Alert.objects.select_for_update().get(pk=alert.pk)
            if alert.status != 'confirmed':
                raise ValidationError('提醒状态已变化，请刷新后重试')
            alert.status = 'processing'
            alert.save(update_fields=['status'])
        else:
            task = InspectionTask.objects.select_for_update().get(pk=data['task'].pk)
            if task.status not in ('review', 'completed'):
                raise ValidationError('巡检状态已变化，请刷新后重试')
            payload = {key: data[key] for key in ('title', 'description', 'due_date')}
            payload.update(task_id=task.pk, device_id=data['device'].pk, assignee_id=data['assignee'].pk)
            # Old clients without a request ID can retry the exact same issue safely.
            identity = ('request', request_id) if request_id else ('legacy', payload)
            dispatch_key = hashlib.sha256(json.dumps([request.user.pk, identity], default=str, sort_keys=True).encode()).hexdigest()
            prior = WorkOrder.objects.filter(dispatch_key=dispatch_key).first()
            if prior:
                if any(getattr(prior, key) != value for key, value in payload.items()):
                    return Response({'detail': '派工请求标识已使用，请重新创建工单'}, status=409)
                return Response(self.get_serializer(prior).data)
        obj = serializer.save(created_by=request.user, dispatch_key=dispatch_key)
        WorkLog.objects.create(order=obj, author=request.user, action='dispatch', note=obj.description)
        audit(request.user, '创建处理工单', obj)
        return Response(self.get_serializer(obj).data, status=201)

    @action(detail=True, methods=['post'])
    @transaction.atomic
    def transition(self, request, pk=None):
        obj = get_object_or_404(self.get_queryset().select_for_update(), pk=pk)
        act, old = request.data.get('action'), obj.status
        note = note_required(request.data)
        if act in ['start', 'submit']:
            require_role(request.user, 'inspector')
            if obj.assignee_id != request.user.pk:
                raise PermissionDenied()
            if act == 'start' and old == 'assigned':
                obj.status = 'running'
            elif act == 'submit' and old == 'running':
                obj.status, obj.submitted_by = 'review', request.user
            else:
                raise ValidationError('该状态不能执行此操作')
        else:
            require_role(request.user, 'manager')
            if act == 'approve' and old == 'review':
                if obj.submitted_by_id == request.user.pk:
                    raise PermissionDenied('处理人不能验收自己的工单')
                obj.status, obj.reviewer, obj.closed_at = 'closed', request.user, timezone.now()
            elif act == 'return' and old == 'review':
                obj.status = 'running'
            elif act == 'cancel' and old in ['assigned', 'running']:
                obj.status, obj.closed_at = 'cancelled', timezone.now()
            else:
                raise ValidationError('该状态不能执行此操作')
        obj.save()
        WorkLog.objects.create(order=obj, author=request.user, action=act, note=note)
        if obj.alert_id and obj.status in ['closed', 'cancelled']:
            Alert.objects.filter(pk=obj.alert_id).update(status='closed', closed_at=timezone.now(),
                resolution='processed' if obj.status == 'closed' else 'cancelled', note=note)
        audit(request.user, f'工单:{act}', obj, {'from': old, 'to': obj.status, 'note': note})
        return Response(self.get_serializer(obj).data)


class AuditView(mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = AuditSerializer
    def get_queryset(self):
        qs = Audit.objects.select_related('actor').order_by('-id')
        user = self.request.user
        if user.role == 'admin':
            return qs.filter(category='admin')
        qs = qs.filter(category='business', station_id__in=business_devices_for(user).values('station_id'))
        return qs.filter(actor=user) if user.role == 'inspector' else qs


@api_view(['GET'])
def dashboard(request):
    user = request.user
    batch = request.query_params.get('batch', 'current')
    if batch not in ('current', 'all'):
        raise ValidationError('无效的回放批次范围')
    due_by = request.query_params.get('due_by')
    if due_by:
        try:
            if date.fromisoformat(due_by).isoformat() != due_by:
                raise ValueError
        except ValueError:
            raise ValidationError('截止日期格式须为 YYYY-MM-DD')
    scope = ','.join(map(str, user.stations.order_by('id').values_list('id', flat=True)))
    try:
        revision = cache.get('power:dashboard-revision', 0)
        key = f'power:dash:v2:{due_by}:{batch}:{timezone.localdate()}:{user.id}:{user.role}:{scope}:{revision}'
        cached = cache.get(key)
        if cached is not None:
            return Response({**cached, 'cache': 'hit'})
    except Exception:
        logger.warning('工作台缓存读取失败，改用数据库', exc_info=True)
        key = None
    if user.role == 'admin':
        data = {'devices': Device.objects.count(), 'active_devices': Device.objects.filter(is_active=True).count(),
                'stations': Station.objects.count(), 'users': User.objects.filter(is_superuser=False).count(),
                'recent_tasks': [], 'recent_alerts': [], 'station_summary': []}
    else:
        devices = business_devices_for(user)
        tasks = dispatched_tasks().filter(device__in=devices).select_related('device', 'assignee')
        orders = WorkOrder.objects.filter(device__in=devices)
        if user.role == 'inspector':
            tasks, orders = tasks.filter(assignee=user), orders.filter(assignee=user)
        alerts = filter_records(Alert.objects.filter(source__device__in=devices), {'batch': batch})
        orders = filter_records(orders, {'batch': batch})
        cutoff = timezone.localdate()
        if due_by:
            tasks = tasks.filter(due_date__lte=due_by)
            orders = orders.filter(due_date__lte=due_by)
        closed = orders.filter(status='closed', closed_at__isnull=False)
        duration = closed.aggregate(mean=Avg(F('closed_at') - F('created_at')))['mean']
        completed = tasks.filter(status='completed').count()
        due = tasks.filter(due_date__lte=cutoff).exclude(status='cancelled')
        data = {'devices': devices.count(), 'active_devices': devices.filter(is_active=True).count(),
                'tasks_pending': tasks.filter(status='assigned').count(),
                'tasks_running': tasks.filter(status='running').count(),
                'tasks_review': tasks.filter(status='review').count(),
                'tasks_overdue': due.filter(due_date__lt=cutoff).exclude(status='completed').count(),
                'task_completion': round(100 * due.filter(status='completed').count() / due.count(), 1) if due.exists() else None,
                'tasks_completed': completed, 'alerts_open': alerts.exclude(status='closed').count(),
                'orders_open': orders.exclude(status__in=['closed', 'cancelled']).count(),
                'orders_closed': closed.count(), 'orders_cancelled': orders.filter(status='cancelled').count(),
                'orders_avg_hours': round(duration.total_seconds() / 3600, 2) if duration is not None else None,
                'orders_review': orders.filter(status='review').count(),
                'recent_tasks': TaskSerializer(with_history(tasks).order_by('-id')[:5], many=True).data,
                'recent_alerts': AlertSerializer(with_history(alerts).order_by('-id')[:5], many=True).data,
                'station_summary': list(devices.values('station__name').annotate(count=Count('id'))),
                'task_status': list(tasks.values('status').annotate(count=Count('id'))),
                'alert_status': list(alerts.values('status').annotate(count=Count('id')))}
    data['batch'] = batch
    data['as_of'] = timezone.now().isoformat()
    try:
        if key:
            cache.set(key, data, 30)
    except Exception:
        logger.warning('工作台缓存写入失败', exc_info=True)
    return Response({**data, 'cache': 'miss' if key else 'fallback'})


def safe_cell(value):
    text = str(value) if value is not None else ''
    return "'" + text if text.lstrip().startswith(('=', '+', '-', '@', '\t', '\r')) else text


@api_view(['GET'])
def export_report(request):
    kind = request.query_params.get('kind', 'tasks')
    if kind == 'users':
        require_role(request.user, 'admin')
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['编号', '登录账号', '姓名', '角色', '授权站房', '启用状态'])
        for user in User.objects.filter(is_superuser=False).order_by('id').prefetch_related('stations'):
            names = '、'.join(station.name for station in user.stations.all())
            writer.writerow([safe_cell(v) for v in [user.pk, user.username, user.display_name, user.get_role_display(),
                                                    names, '启用' if user.is_active else '停用']])
        return csv_response(output, kind)
    require_role(request.user, 'manager', 'inspector')
    models_by_kind = {'tasks': InspectionTask, 'orders': WorkOrder, 'alerts': Alert}
    if kind not in models_by_kind:
        raise ValidationError('未知报表类型')
    qs = filter_records(visible_records(models_by_kind[kind], request.user), request.query_params)
    if kind == 'tasks' and request.query_params.get('dispatched') == '1':
        qs = qs.exclude(status='draft').filter(cancelled_from_draft=False)
    if device_id := request.query_params.get('device'):
        get_object_or_404(business_devices_for(request.user), pk=device_id)
    output = io.StringIO()
    writer = csv.writer(output)
    if kind == 'tasks':
        writer.writerow(['编号', '设备', '任务', '执行人', '截止日', '状态', '完成时间'])
        for row in qs.order_by('id'):
            writer.writerow([safe_cell(v) for v in [row.id, row.device.name, row.title, row.assignee.display_name, row.due_date, row.get_status_display(), row.completed_at]])
    elif kind == 'orders':
        writer.writerow(['编号', '设备', '工单', '执行人', '状态', '创建时间', '关闭时间', '验收处理时长小时'])
        for row in qs.order_by('id'):
            hours = round((row.closed_at - row.created_at).total_seconds() / 3600, 2) if row.status == 'closed' and row.closed_at else ''
            writer.writerow([safe_cell(v) for v in [row.id, row.device.name, row.title, row.assignee.display_name, row.get_status_display(), row.created_at, row.closed_at, hours]])
    else:
        writer.writerow(['编号', '设备', '提醒类型', '原始数据时间', '触发值', '演示阈值', '状态', '回放批次'])
        for row in qs.order_by('id'):
            writer.writerow([safe_cell(v) for v in [row.id, row.source.device.name, row.get_kind_display(),
                             row.last_time, row.value, row.threshold, row.get_status_display(), row.replay_batch]])
    return csv_response(output, kind)


def csv_response(output, kind):
    response = HttpResponse('\ufeff' + output.getvalue(), content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="powerops-{kind}.csv"'
    return response


def attachment_parent(request, kind, pk):
    if kind not in ['task', 'order']:
        raise ValidationError('附件对象须为task或order')
    cls = InspectionTask if kind == 'task' else WorkOrder
    qs = visible_records(cls, request.user)
    return get_object_or_404(qs, pk=pk)


@api_view(['GET', 'POST'])
def attachments(request, kind, pk):
    parent = attachment_parent(request, kind, pk)
    if request.method == 'GET':
        return Response(list(Attachment.objects.filter(**{kind: parent}).values('id', 'original_name', 'size', 'created_at')))
    require_role(request.user, 'inspector')
    if parent.status != 'running':
        raise ValidationError('仅执行中的本人任务或工单可以上传附件')
    file = request.FILES.get('file')
    if not file or file.size > 3 * 1024 * 1024:
        raise ValidationError('请上传不超过3MB的PNG或JPEG照片')
    try:
        photo = Image.open(file)
        if photo.format not in ['JPEG', 'PNG'] or photo.width * photo.height > 20_000_000:
            raise ValidationError('仅支持合理尺寸的PNG或JPEG照片')
        photo.verify()
        file.seek(0)
        # Decode and re-encode to strip metadata and appended executable payloads.
        photo = Image.open(file).convert('RGB')
        clean = io.BytesIO()
        photo.save(clean, format='JPEG', quality=90)
        from django.core.files.base import ContentFile
        upload = ContentFile(clean.getvalue(), name=uuid.uuid4().hex + '.jpg')
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise ValidationError('图片内容无效')
    obj = Attachment.objects.create(**{kind: parent}, author=request.user, original_name=file.name[:120],
        file=upload, content_type='image/jpeg', size=upload.size)
    audit(request.user, '上传巡检照片', parent, {'attachment': obj.pk})
    return Response({'id': obj.pk, 'name': obj.original_name}, status=201)


@api_view(['GET'])
def download_attachment(request, pk):
    obj = get_object_or_404(Attachment, pk=pk)
    attachment_parent(request, 'task' if obj.task_id else 'order', obj.task_id or obj.order_id)
    response = FileResponse(obj.file.open('rb'), content_type='image/jpeg')
    response['Content-Disposition'] = f'inline; filename="inspection-{obj.pk}.jpg"'
    response['X-Content-Type-Options'] = 'nosniff'
    return response
