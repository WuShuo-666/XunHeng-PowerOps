from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q


class Station(models.Model):
    name = models.CharField(max_length=80, unique=True)
    code = models.CharField(max_length=30, unique=True)
    location = models.CharField(max_length=150, blank=True)
    description = models.TextField(blank=True)


class User(AbstractUser):
    ROLE = [('admin', '系统管理员'), ('manager', '运维负责人'), ('inspector', '巡检人员')]
    role = models.CharField(max_length=12, choices=ROLE, default='inspector')
    display_name = models.CharField(max_length=50)
    stations = models.ManyToManyField(Station, blank=True)


class Device(models.Model):
    station = models.ForeignKey(Station, on_delete=models.PROTECT)
    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=100)
    model_name = models.CharField(max_length=100, blank=True)
    installation_location = models.CharField(max_length=150, blank=True)
    commissioned_on = models.DateField(null=True, blank=True)
    responsible = models.CharField(max_length=50, blank=True)
    is_active = models.BooleanField(default=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class InspectionPlan(models.Model):
    device = models.ForeignKey(Device, on_delete=models.PROTECT)
    title = models.CharField(max_length=100)
    assignee = models.ForeignKey(User, on_delete=models.PROTECT)
    period_days = models.PositiveIntegerField(default=7)
    next_due = models.DateField()
    checklist = models.JSONField(default=list)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')


class InspectionTask(models.Model):
    STATUS = [('draft', '草稿'), ('assigned', '待执行'), ('running', '执行中'),
              ('review', '待复核'), ('completed', '已完成'), ('cancelled', '已取消')]
    device = models.ForeignKey(Device, on_delete=models.PROTECT, related_name='tasks')
    cancelled_from_draft = models.BooleanField(default=False, editable=False)
    plan = models.ForeignKey(InspectionPlan, on_delete=models.PROTECT, null=True, blank=True)
    title = models.CharField(max_length=100)
    assignee = models.ForeignKey(User, on_delete=models.PROTECT)
    due_date = models.DateField()
    checklist = models.JSONField(default=list)
    status = models.CharField(max_length=12, choices=STATUS, default='assigned')
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['plan', 'due_date'], name='unique_plan_due')]


class TaskSubmission(models.Model):
    task = models.ForeignKey(InspectionTask, on_delete=models.PROTECT, related_name='submissions')
    author = models.ForeignKey(User, on_delete=models.PROTECT)
    checks = models.JSONField(default=dict)
    note = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)


class DataSource(models.Model):
    device = models.OneToOneField(Device, on_delete=models.PROTECT, related_name='data_source')
    name = models.CharField(max_length=60)
    series_key = models.CharField(max_length=30)
    provenance = models.TextField()
    checksum = models.CharField(max_length=64, blank=True)
    scale = models.CharField(max_length=80, default='原始OT尺度；单位待核实')
    timezone_note = models.CharField(max_length=100, default='原始无时区时间，不换算时区')
    cursor = models.CharField(max_length=19, blank=True)
    replay_batch = models.CharField(max_length=40, default='demo-v1')
    revision = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)


class Reading(models.Model):
    source = models.ForeignKey(DataSource, on_delete=models.PROTECT, related_name='readings')
    source_time = models.CharField(max_length=19)
    OT = models.FloatField()
    HUFL = models.FloatField()
    HULL = models.FloatField()
    MUFL = models.FloatField()
    MULL = models.FloatField()
    LUFL = models.FloatField()
    LULL = models.FloatField()
    class Meta:
        constraints = [models.UniqueConstraint(fields=['source', 'source_time'], name='unique_source_time')]
        ordering = ['source_time']


class ModelVersion(models.Model):
    station = models.ForeignKey(Station, on_delete=models.PROTECT)
    name = models.CharField(max_length=80, unique=True)
    series_key = models.CharField(max_length=30)
    relative_path = models.CharField(max_length=200)
    checksum = models.CharField(max_length=64)
    training_cutoff = models.CharField(max_length=19)
    metrics = models.JSONField(default=dict)
    parameters = models.JSONField(default=dict)
    is_published = models.BooleanField(default=False)
    published_by = models.ForeignKey(User, on_delete=models.PROTECT, null=True)
    published_at = models.DateTimeField(null=True)


class AlertRule(models.Model):
    source = models.ForeignKey(DataSource, on_delete=models.PROTECT)
    threshold = models.FloatField()
    version = models.PositiveIntegerField()
    description = models.CharField(max_length=200, default='训练区间OT的95%分位数，仅用于演示')
    created_by = models.ForeignKey(User, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['source', 'version'], name='unique_source_rule')]


class Prediction(models.Model):
    source = models.ForeignKey(DataSource, on_delete=models.PROTECT)
    model = models.ForeignKey(ModelVersion, on_delete=models.PROTECT)
    rule = models.ForeignKey(AlertRule, on_delete=models.PROTECT)
    replay_batch = models.CharField(max_length=40)
    source_time = models.CharField(max_length=19)
    target_time = models.CharField(max_length=19)
    value = models.FloatField()
    threshold = models.FloatField()
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['source', 'model', 'rule', 'replay_batch', 'source_time'], name='unique_prediction')]


class Alert(models.Model):
    STATUS = [('new', '待确认'), ('confirmed', '已确认'), ('processing', '处理中'), ('closed', '已结束')]
    source = models.ForeignKey(DataSource, on_delete=models.PROTECT)
    rule = models.ForeignKey(AlertRule, on_delete=models.PROTECT)
    kind = models.CharField(max_length=12, choices=[('observed', '当前油温越限'), ('forecast', '下一小时风险')])
    replay_batch = models.CharField(max_length=40)
    status = models.CharField(max_length=12, choices=STATUS, default='new')
    first_time = models.CharField(max_length=19)
    last_time = models.CharField(max_length=19)
    value = models.FloatField()
    peak_value = models.FloatField()
    threshold = models.FloatField()
    trigger_count = models.PositiveIntegerField(default=1)
    prediction = models.ForeignKey(Prediction, on_delete=models.PROTECT, null=True)
    resolution = models.CharField(max_length=30, blank=True)
    note = models.TextField(blank=True)
    confirmed_by = models.ForeignKey(User, on_delete=models.PROTECT, null=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True)


class WorkOrder(models.Model):
    # Nullable for pre-migration orders and one-to-one alert dispatches.
    dispatch_key = models.CharField(max_length=64, null=True, unique=True, editable=False)
    STATUS = [('assigned', '待处理'), ('running', '处理中'), ('review', '待复核'),
              ('closed', '已关闭'), ('cancelled', '已取消')]
    device = models.ForeignKey(Device, on_delete=models.PROTECT, related_name='orders')
    alert = models.OneToOneField(Alert, on_delete=models.PROTECT, null=True, blank=True)
    task = models.ForeignKey(InspectionTask, on_delete=models.PROTECT, null=True, blank=True)
    title = models.CharField(max_length=100)
    description = models.TextField()
    assignee = models.ForeignKey(User, on_delete=models.PROTECT)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')
    status = models.CharField(max_length=12, choices=STATUS, default='assigned')
    due_date = models.DateField()
    submitted_by = models.ForeignKey(User, on_delete=models.PROTECT, null=True, related_name='+')
    reviewer = models.ForeignKey(User, on_delete=models.PROTECT, null=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    closed_at = models.DateTimeField(null=True)
    class Meta:
        constraints = [models.CheckConstraint(condition=Q(alert__isnull=False) | Q(task__isnull=False), name='order_requires_source')]


class WorkLog(models.Model):
    order = models.ForeignKey(WorkOrder, on_delete=models.PROTECT, related_name='logs')
    author = models.ForeignKey(User, on_delete=models.PROTECT)
    action = models.CharField(max_length=20)
    note = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)


class Attachment(models.Model):
    task = models.ForeignKey(InspectionTask, on_delete=models.PROTECT, null=True, related_name='attachments')
    order = models.ForeignKey(WorkOrder, on_delete=models.PROTECT, null=True, related_name='attachments')
    author = models.ForeignKey(User, on_delete=models.PROTECT)
    original_name = models.CharField(max_length=120)
    file = models.FileField(upload_to='%Y/%m')
    content_type = models.CharField(max_length=30)
    size = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.CheckConstraint(condition=(Q(task__isnull=False) & Q(order__isnull=True)) | (Q(task__isnull=True) & Q(order__isnull=False)), name='attachment_one_owner')]


class Audit(models.Model):
    actor = models.ForeignKey(User, on_delete=models.PROTECT, null=True)
    station = models.ForeignKey(Station, on_delete=models.PROTECT, null=True)
    category = models.CharField(max_length=20)
    action = models.CharField(max_length=60)
    object_type = models.CharField(max_length=30)
    object_id = models.PositiveIntegerField(null=True)
    detail = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)


class ImportBatch(models.Model):
    source = models.ForeignKey(DataSource, on_delete=models.PROTECT)
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    checksum = models.CharField(max_length=64)
    rows_added = models.PositiveIntegerField()
    rows_duplicate = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)


class AlertEvidence(models.Model):
    alert = models.ForeignKey(Alert, on_delete=models.PROTECT, related_name='evidence')
    source = models.ForeignKey(DataSource, on_delete=models.PROTECT)
    rule = models.ForeignKey(AlertRule, on_delete=models.PROTECT)
    replay_batch = models.CharField(max_length=40)
    kind = models.CharField(max_length=12)
    source_time = models.CharField(max_length=19)
    target_time = models.CharField(max_length=19)
    value = models.FloatField()
    class Meta:
        constraints = [models.UniqueConstraint(fields=['source', 'rule', 'replay_batch', 'kind', 'source_time'], name='unique_alert_evidence')]
