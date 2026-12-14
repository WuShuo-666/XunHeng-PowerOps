from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from .models import *
from .services import business_devices_for, validate_assignee, validate_checklist, active_device


class StationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Station
        fields = ['id', 'name', 'code', 'location', 'description']


class UserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, min_length=10)
    role_label = serializers.CharField(source='get_role_display', read_only=True)
    class Meta:
        model = User
        fields = ['id', 'username', 'display_name', 'role', 'role_label', 'stations', 'is_active', 'password']

    def validate(self, data):
        if not self.instance and not data.get('password'):
            raise serializers.ValidationError({'password': '新账号需要设置密码'})
        if 'password' in data:
            validate_password(data['password'], self.instance or User(username=data.get('username', '')))
        actor = self.context['request'].user
        if self.instance and self.instance.pk == actor.pk:
            if data.get('role', actor.role) != actor.role or not data.get('is_active', True):
                raise serializers.ValidationError('不能更改自己的管理角色或停用自己')
        return data

    def create(self, validated_data):
        stations = validated_data.pop('stations', [])
        password = validated_data.pop('password')
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        user.stations.set(stations)
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        instance = super().update(instance, validated_data)
        if password:
            instance.set_password(password)
            instance.save(update_fields=['password'])
        return instance


class DeviceSerializer(serializers.ModelSerializer):
    station_name = serializers.CharField(source='station.name', read_only=True)
    source_id = serializers.SerializerMethodField()
    class Meta:
        model = Device
        fields = ['id', 'station', 'station_name', 'code', 'name', 'model_name', 'installation_location',
                  'commissioned_on', 'responsible', 'is_active', 'description', 'created_at', 'source_id']
        read_only_fields = ['created_at']
    def get_source_id(self, obj):
        try:
            return obj.data_source.pk
        except DataSource.DoesNotExist:
            return None


class ScopedSerializer(serializers.ModelSerializer):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get('request')
        if request and 'device' in self.fields:
            self.fields['device'].queryset = business_devices_for(request.user)
        if request and 'source' in self.fields and not self.fields['source'].read_only:
            self.fields['source'].queryset = DataSource.objects.filter(device__in=business_devices_for(request.user))


class PlanSerializer(ScopedSerializer):
    device_name = serializers.CharField(source='device.name', read_only=True)
    assignee_name = serializers.CharField(source='assignee.display_name', read_only=True)
    period_days = serializers.IntegerField(min_value=1, max_value=365)
    class Meta:
        model = InspectionPlan
        fields = ['id', 'device', 'device_name', 'title', 'assignee', 'assignee_name', 'period_days',
                  'next_due', 'checklist', 'is_active', 'created_by']
        read_only_fields = ['created_by']
    def validate(self, data):
        device = data.get('device', getattr(self.instance, 'device', None))
        # A manager must still be able to stop a plan after its device/person is disabled.
        if data.get('is_active', getattr(self.instance, 'is_active', True)):
            active_device(device)
            validate_assignee(data.get('assignee', getattr(self.instance, 'assignee', None)), device)
        validate_checklist(data.get('checklist', getattr(self.instance, 'checklist', [])))
        return data


class TaskSerializer(ScopedSerializer):
    device_active = serializers.BooleanField(source='device.is_active', read_only=True)
    status = serializers.ChoiceField(choices=['draft', 'assigned'], default='assigned')
    device_name = serializers.CharField(source='device.name', read_only=True)
    device_code = serializers.CharField(source='device.code', read_only=True)
    assignee_name = serializers.CharField(source='assignee.display_name', read_only=True)
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    submissions = serializers.SerializerMethodField()
    class Meta:
        model = InspectionTask
        fields = ['id', 'device', 'device_name', 'device_code', 'device_active', 'plan', 'title', 'assignee', 'assignee_name',
                  'due_date', 'checklist', 'status', 'status_label', 'notes', 'created_by', 'created_at',
                  'updated_at', 'completed_at', 'submissions']
        read_only_fields = ['plan', 'created_by', 'created_at', 'updated_at', 'completed_at']
    def get_submissions(self, obj):
        return [{'id': row.id, 'author': row.author.display_name, 'checks': row.checks, 'note': row.note,
                 'created_at': row.created_at} for row in obj.submissions.all()]
    def validate(self, data):
        device = data.get('device', getattr(self.instance, 'device', None))
        active_device(device)
        validate_assignee(data.get('assignee', getattr(self.instance, 'assignee', None)), device)
        validate_checklist(data.get('checklist', getattr(self.instance, 'checklist', [])))
        return data


class SourceSerializer(ScopedSerializer):
    device_name = serializers.CharField(source='device.name', read_only=True)
    station = serializers.IntegerField(source='device.station_id', read_only=True)
    row_count = serializers.SerializerMethodField()
    class Meta:
        model = DataSource
        fields = ['id', 'device', 'device_name', 'station', 'name', 'series_key', 'provenance', 'checksum', 'scale',
                  'timezone_note', 'cursor', 'replay_batch', 'revision', 'created_at', 'row_count']
        read_only_fields = ['checksum', 'cursor', 'replay_batch', 'revision', 'created_at']
    def get_row_count(self, obj):
        return obj.reading_count if hasattr(obj, 'reading_count') else obj.readings.count()


class ModelSerializer(serializers.ModelSerializer):
    station_name = serializers.CharField(source='station.name', read_only=True)
    class Meta:
        model = ModelVersion
        fields = ['id', 'station', 'station_name', 'name', 'series_key', 'training_cutoff', 'metrics',
                  'parameters', 'is_published', 'published_at']
        read_only_fields = fields


class RuleSerializer(ScopedSerializer):
    device_name = serializers.CharField(source='source.device.name', read_only=True)
    class Meta:
        model = AlertRule
        fields = ['id', 'source', 'device_name', 'threshold', 'version', 'description', 'created_at', 'created_by']
        read_only_fields = ['version', 'created_at', 'created_by']
    def validate_threshold(self, value):
        import math
        if not math.isfinite(value):
            raise serializers.ValidationError('阈值必须为有限数值')
        return value


class AlertSerializer(serializers.ModelSerializer):
    model_name = serializers.CharField(source='prediction.model.name', default=None, read_only=True)
    device_active = serializers.BooleanField(source='source.device.is_active', read_only=True)
    device_id = serializers.IntegerField(source='source.device_id', read_only=True)
    device_name = serializers.CharField(source='source.device.name', read_only=True)
    device_code = serializers.CharField(source='source.device.code', read_only=True)
    kind_label = serializers.CharField(source='get_kind_display', read_only=True)
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    order_id = serializers.SerializerMethodField()
    class Meta:
        model = Alert
        fields = ['id', 'source', 'device_id', 'device_name', 'device_code', 'kind', 'kind_label', 'status',
                  'status_label', 'rule', 'replay_batch', 'first_time', 'last_time', 'value', 'peak_value',
                  'threshold', 'trigger_count', 'prediction', 'resolution', 'note', 'confirmed_by', 'device_active', 'model_name', 'created_at', 'closed_at', 'order_id']
        read_only_fields = fields
    def get_order_id(self, obj):
        try:
            return obj.workorder.pk
        except WorkOrder.DoesNotExist:
            return None


class OrderSerializer(ScopedSerializer):
    request_id = serializers.CharField(max_length=80, required=False, write_only=True)
    device_name = serializers.CharField(source='device.name', read_only=True)
    assignee_name = serializers.CharField(source='assignee.display_name', read_only=True)
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    logs = serializers.SerializerMethodField()
    class Meta:
        model = WorkOrder
        fields = ['id', 'request_id', 'device', 'device_name', 'alert', 'task', 'title', 'description', 'assignee', 'assignee_name',
                  'status', 'status_label', 'due_date', 'created_by', 'submitted_by', 'reviewer', 'created_at',
                  'updated_at', 'closed_at', 'logs']
        read_only_fields = ['status', 'created_by', 'submitted_by', 'reviewer', 'created_at', 'updated_at', 'closed_at']
    def get_logs(self, obj):
        return [{'id': row.id, 'author': row.author.display_name, 'action': row.action, 'note': row.note,
                 'created_at': row.created_at} for row in obj.logs.all()]
    def validate(self, data):
        device = data.get('device')
        if not device:
            raise serializers.ValidationError({'device': '请指定设备'})
        active_device(device)
        validate_assignee(data.get('assignee'), device)
        alert, task = data.get('alert'), data.get('task')
        if bool(alert) == bool(task):
            raise serializers.ValidationError('请选择且仅选择一个告警或巡检任务来源')
        if alert and (alert.source.device_id != device.pk or alert.status != 'confirmed'):
            raise serializers.ValidationError('告警须属于该设备且已确认')
        if task and (task.device_id != device.pk or task.status not in ['review', 'completed']):
            raise serializers.ValidationError('巡检任务须属于该设备且已提交检查记录')
        return data


class AuditSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source='actor.display_name', default='系统', read_only=True)
    class Meta:
        model = Audit
        fields = ['id', 'actor_name', 'station', 'category', 'action', 'object_type', 'object_id', 'detail', 'created_at']
