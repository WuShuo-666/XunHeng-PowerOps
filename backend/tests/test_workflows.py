import csv
import io
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from django.core.management import call_command
from PIL import Image
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from ops.models import *
from ops.services import generate_plan

pytestmark = pytest.mark.django_db


@pytest.fixture
def world(settings):
    settings.CACHES = {**settings.CACHES, 'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
                                                     'LOCATION': 'workflow-tests'}}
    from django.core.cache import cache
    cache.clear()
    a = Station.objects.create(name='A', code='A')
    b = Station.objects.create(name='B', code='B')
    users = {}
    for name, role, station in [('admin', 'admin', a), ('manager', 'manager', a), ('other', 'manager', b),
                                 ('inspector', 'inspector', a), ('outsider', 'inspector', b)]:
        user = User.objects.create_user(username=name, password='TestingPassword@37', display_name=name, role=role)
        user.stations.add(station)
        users[name] = user
    d1 = Device.objects.create(station=a, name='设备A', code='A01')
    d2 = Device.objects.create(station=b, name='设备B', code='B01')
    task = InspectionTask.objects.create(device=d1, title='外观巡检', assignee=users['inspector'],
        due_date=timezone.localdate(), checklist=['外观', '油位'], created_by=users['manager'])
    source = DataSource.objects.create(device=d1, name='实验序列', series_key='ETTh1', provenance='test')
    rule = AlertRule.objects.create(source=source, threshold=30, version=1, created_by=users['manager'])
    alert = Alert.objects.create(source=source, rule=rule, kind='forecast', replay_batch='test',
        first_time='2018-04-01 00:00:00', last_time='2018-04-01 00:00:00', value=35, peak_value=35, threshold=30)
    return dict(users=users, a=a, b=b, d1=d1, d2=d2, task=task, source=source, rule=rule, alert=alert)


def client(user=None):
    cli = APIClient()
    if user:
        cli.force_authenticate(user=user)
    return cli


def action(cli, resource, obj, operation, **kwargs):
    return cli.post(f'/api/{resource}/{obj.id}/transition/', {'action': operation, **kwargs}, format='json')


def test_anonymous_is_denied():
    assert client().get('/api/devices/').status_code == 401


@pytest.mark.parametrize('resource', ['devices', 'tasks', 'sources', 'alerts'])
def test_cross_station_reads_hidden(world, resource):
    cli = client(world['users']['other'])
    assert cli.get(f'/api/{resource}/').json()['count'] == (1 if resource == 'devices' else 0)
    obj = world[{'devices': 'd1', 'tasks': 'task', 'sources': 'source', 'alerts': 'alert'}[resource]]
    assert cli.get(f'/api/{resource}/{obj.pk}/').status_code == 404


def test_admin_cannot_confirm_alert_or_read_business(world):
    cli = client(world['users']['admin'])
    assert action(cli, 'alerts', world['alert'], 'confirm', note='检查').status_code == 403
    assert cli.get('/api/tasks/').json()['count'] == 0


def test_inspector_cannot_change_rule_or_assign(world):
    cli = client(world['users']['inspector'])
    assert cli.post('/api/rules/', {'source': world['source'].pk, 'threshold': 20}).status_code == 403
    payload = dict(device=world['d1'].pk, title='x', assignee=world['users']['inspector'].pk,
                   due_date=str(timezone.localdate()), checklist=['外观'])
    assert cli.post('/api/tasks/', payload, format='json').status_code == 403


def test_cross_station_assignment_rejected(world):
    cli = client(world['users']['manager'])
    payload = dict(device=world['d1'].pk, title='x', assignee=world['users']['outsider'].pk,
                   due_date=str(timezone.localdate()), checklist=['外观'])
    assert cli.post('/api/tasks/', payload, format='json').status_code == 400


def test_task_submit_return_approve_retains_versions(world):
    worker, lead = client(world['users']['inspector']), client(world['users']['manager'])
    task = world['task']
    assert action(worker, 'tasks', task, 'submit', checks={'外观': 'pass'}, note='x').status_code == 400
    assert action(worker, 'tasks', task, 'start').status_code == 200
    assert action(worker, 'tasks', task, 'submit', checks={'外观': 'pass'}, note='x').status_code == 400
    valid = {'外观': 'pass', '油位': 'issue'}
    assert action(worker, 'tasks', task, 'submit', checks=valid, note='发现需复查项').status_code == 200
    assert action(worker, 'tasks', task, 'approve', note='自验收').status_code == 403
    assert action(lead, 'tasks', task, 'return', note='补充情况').status_code == 200
    assert action(worker, 'tasks', task, 'submit', checks=valid, note='已补充').status_code == 200
    assert action(lead, 'tasks', task, 'approve', note='复核通过').status_code == 200
    assert action(lead, 'tasks', task, 'approve', note='重复点击').status_code == 400
    assert task.submissions.count() == 2
    task.refresh_from_db()
    assert task.status == 'completed' and task.completed_at


def create_order(world):
    lead = client(world['users']['manager'])
    assert action(lead, 'alerts', world['alert'], 'confirm', note='确认需检查').status_code == 200
    payload = dict(device=world['d1'].pk, alert=world['alert'].pk, title='核查油温趋势',
                   description='现场检查并记录情况', assignee=world['users']['inspector'].pk,
                   due_date=str(timezone.localdate()))
    response = lead.post('/api/orders/', payload, format='json')
    assert response.status_code == 201, response.data
    assert lead.post('/api/orders/', payload, format='json').status_code in [400, 409]
    return WorkOrder.objects.get(pk=response.data['id'])


def test_full_alert_order_cycle_and_duplicate_dispatch(world):
    order = create_order(world)
    worker, lead = client(world['users']['inspector']), client(world['users']['manager'])
    assert action(lead, 'orders', order, 'approve', note='跳过执行').status_code == 400
    assert action(worker, 'orders', order, 'start', note='开始检查').status_code == 200
    assert action(worker, 'orders', order, 'submit', note='已完成检查').status_code == 200
    assert action(lead, 'orders', order, 'return', note='补充依据').status_code == 200
    assert action(worker, 'orders', order, 'submit', note='已补充').status_code == 200
    assert action(lead, 'orders', order, 'approve', note='复核通过').status_code == 200
    order.refresh_from_db()
    world['alert'].refresh_from_db()
    assert order.status == 'closed' and world['alert'].resolution == 'processed'
    assert order.logs.count() == 6


def test_self_review_blocked_even_after_role_change(world):
    order = create_order(world)
    user = world['users']['inspector']
    order.status, order.submitted_by = 'review', user
    order.save()
    user.role = 'manager'
    user.save()
    assert action(client(user), 'orders', order, 'approve', note='不能自验收').status_code == 403


def test_false_positive_keeps_reason(world):
    response = action(client(world['users']['manager']), 'alerts', world['alert'], 'false_positive', note='模拟规则不适用')
    assert response.status_code == 200
    world['alert'].refresh_from_db()
    assert world['alert'].resolution == 'false_positive' and world['alert'].note


def test_inactive_device_blocks_new_tasks_but_keeps_history(world):
    world['d1'].is_active = False
    world['d1'].save()
    lead = client(world['users']['manager'])
    payload = dict(device=world['d1'].pk, title='x', assignee=world['users']['inspector'].pk,
                   due_date=str(timezone.localdate()), checklist=['外观'])
    assert lead.post('/api/tasks/', payload, format='json').status_code == 400
    assert lead.get(f'/api/tasks/{world["task"].pk}/').status_code == 200


def test_plan_generation_is_idempotent(world):
    plan = InspectionPlan.objects.create(device=world['d1'], title='每周', assignee=world['users']['inspector'],
        period_days=7, next_due=timezone.localdate(), checklist=['外观'], created_by=world['users']['manager'])
    assert generate_plan(plan) == 1
    assert generate_plan(plan) == 0
    assert InspectionTask.objects.filter(plan=plan).count() == 1


def csv_file(body):
    return SimpleUploadedFile('data.csv', ('date,HUFL,HULL,MUFL,MULL,LUFL,LULL,OT\n' + body).encode(), content_type='text/csv')


def test_import_preview_duplicates_and_atomic_conflicts(world):
    cli = client(world['users']['manager'])
    url = f'/api/sources/{world["source"].pk}/import/'
    row = '2018-04-01 00:00:00,1,2,3,4,5,6,7\n'
    assert cli.post(url, {'file': csv_file(row), 'preview': '1'}).data['rows_new'] == 1
    assert Reading.objects.count() == 0
    assert cli.post(url, {'file': csv_file(row)}).data['rows_new'] == 1
    assert cli.post(url, {'file': csv_file(row)}).data['rows_duplicate'] == 1
    conflict = '2018-04-01 01:00:00,1,2,3,4,5,6,7\n2018-04-01 00:00:00,1,2,3,4,5,6,99\n'
    assert cli.post(url, {'file': csv_file(conflict)}).status_code == 400
    assert Reading.objects.count() == 1


@pytest.mark.parametrize('body', ['bad,1,2,3,4,5,6,7\n', '2018-04-01 00:00:00,1,2,3,4,5,6,nan\n', '2018-04-01 00:30:00,1,2,3,4,5,6,7\n'])
def test_malformed_import_rejected(world, body):
    response = client(world['users']['manager']).post(f'/api/sources/{world["source"].pk}/import/', {'file': csv_file(body)})
    assert response.status_code == 400
    assert Reading.objects.count() == 0


def test_replay_missing_history_not_reported_safe(world):
    source = world['source']
    Reading.objects.create(source=source, source_time='2018-04-01 00:00:00', **{f: 1 for f in ['OT', 'HUFL', 'HULL', 'MUFL', 'MULL', 'LUFL', 'LULL']})
    response = client(world['users']['manager']).post(f'/api/sources/{source.pk}/replay/', {'mode': 'seek', 'time': '2018-04-01 00:00:00'})
    assert response.status_code == 200
    assert response.data['results'][0]['prediction'] is None
    assert 'reason' in response.data['results'][0]


def test_dashboard_cache_outage_does_not_break_scope(world):
    with patch('ops.api.cache.get', side_effect=ConnectionError('unavailable')):
        result = client(world['users']['manager']).get('/api/dashboard/')
    assert result.status_code == 200
    assert result.data['devices'] == 1 and result.data['cache'] == 'fallback'


def test_export_access_and_formula_escaping(world):
    world['task'].title = '=HYPERLINK("test")'
    world['task'].save()
    response = client(world['users']['inspector']).get('/api/export/?kind=tasks')
    assert response.status_code == 200 and "'=HYPERLINK" in response.content.decode('utf-8')
    assert client(world['users']['other']).get(f'/api/export/?device={world["d1"].pk}').status_code == 404


def test_device_location_is_optional_and_admin_editable(world):
    url = f'/api/devices/{world["d1"].pk}/'
    manager = client(world['users']['manager'])
    assert manager.get(url).data['installation_location'] == ''
    changes = {'installation_location': '1号变压器室', 'model_name': '演示型号', 'commissioned_on': '2023-06-01'}
    assert manager.patch(url, changes, format='json').status_code == 403
    assert client(world['users']['admin']).patch(url, changes, format='json').status_code == 200
    details = manager.get(url).data
    assert all(details[key] == value for key, value in changes.items())


def test_filtered_history_and_csv_match_across_pages_and_roles(world):
    manager = world['users']['manager']
    inspector = world['users']['inspector']
    today = timezone.localdate()
    other_device = Device.objects.create(station=world['a'], name='同站设备', code='A02')
    other_inspector = world['users']['outsider']
    other_inspector.stations.add(world['a'])
    for device, state, offset, worker in [
        (other_device, 'assigned', 0, inspector), (world['d1'], 'cancelled', 0, inspector),
        (world['d1'], 'assigned', 1, inspector), (world['d1'], 'assigned', 0, other_inspector),
    ]:
        InspectionTask.objects.create(device=device, title='其他记录', assignee=worker, created_by=manager,
                                      due_date=today + timedelta(days=offset), status=state, checklist=['外观'])
    params = dict(device=world['d1'].pk, status='assigned', date_from=today, date_to=today)
    for user, expected in [(manager, 2), (inspector, 1)]:
        cli = client(user)
        page = cli.get('/api/tasks/', {**params, 'page_size': 1}).json()
        assert page['count'] == expected and len(page['results']) == 1
        report = cli.get('/api/export/', {**params, 'kind': 'tasks'})
        rows = list(csv.reader(io.StringIO(report.content.decode('utf-8-sig'))))[1:]
        ids = {row['id'] for row in cli.get('/api/tasks/', params).json()['results']}
        assert len(rows) == expected and {int(row[0]) for row in rows} == ids
        assert world['task'].pk in ids


def test_alerts_use_source_date_and_orders_use_due_date(world):
    order = create_order(world)
    cli = client(world['users']['manager'])
    for kind, row_id, day, state in [('alerts', world['alert'].pk, '2018-04-01', 'processing'),
                                      ('orders', order.pk, str(order.due_date), 'assigned')]:
        filters = dict(kind=kind, device=world['d1'].pk, status=state, date_from=day, date_to=day)
        assert cli.get(f'/api/{kind}/', filters).json()['results'][0]['id'] == row_id
        assert cli.get('/api/export/', filters).content.decode('utf-8-sig').splitlines()[1].startswith(f'{row_id},')
        filters.update(date_from='2017-01-01', date_to='2017-01-02')
        assert cli.get(f'/api/{kind}/', filters).json()['count'] == 0
        assert len(cli.get('/api/export/', filters).content.splitlines()) == 1
    for params in [{'date_from': '2026-02-30'}, {'date_from': '2026-01-02', 'date_to': '2026-01-01'},
                   {'date_to': '20260402'}, {'status': 'invalid'}]:
        assert cli.get('/api/tasks/', params).status_code == 400
        assert cli.get('/api/export/', params).status_code == 400


def test_photo_content_and_parent_authorization(world, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    task = world['task']
    cli = client(world['users']['inspector'])
    url = f'/api/attachments/task/{task.pk}/'
    assert cli.post(url, {'file': SimpleUploadedFile('x.jpg', b'<script>bad</script>')}).status_code == 400
    action(cli, 'tasks', task, 'start')
    assert cli.post(url, {'file': SimpleUploadedFile('x.jpg', b'<script>bad</script>')}).status_code == 400
    data = io.BytesIO()
    Image.new('RGB', (10, 10), color='white').save(data, format='PNG')
    response = cli.post(url, {'file': SimpleUploadedFile('现场照片.png', data.getvalue())})
    assert response.status_code == 201
    path = f'/api/attachment/{response.data["id"]}/'
    assert client(world['users']['other']).get(path).status_code == 404
    assert cli.get(path).status_code == 200


def test_disabled_account_jwt_rejected(world):
    user = world['users']['manager']
    token = str(RefreshToken.for_user(user).access_token)
    user.is_active = False
    user.save()
    cli = APIClient()
    cli.credentials(HTTP_AUTHORIZATION='Bearer ' + token)
    assert cli.get('/api/me/').status_code == 401


def test_admin_cannot_disable_self(world):
    response = client(world['users']['admin']).patch(f'/api/users/{world["users"]["admin"].pk}/', {'is_active': False}, format='json')
    assert response.status_code == 400


def test_revoking_station_removes_existing_task_access(world):
    user = world['users']['inspector']
    cli = client(user)
    assert cli.get(f'/api/tasks/{world["task"].pk}/').status_code == 200
    user.stations.clear()
    assert cli.get(f'/api/tasks/{world["task"].pk}/').status_code == 404
    assert cli.get('/api/devices/').data['count'] == 0


def test_draft_cannot_start_until_manager_assigns(world):
    lead, worker = client(world['users']['manager']), client(world['users']['inspector'])
    response = lead.post('/api/tasks/', {'device': world['d1'].pk, 'title': '草稿巡检', 'status': 'draft',
        'assignee': world['users']['inspector'].pk, 'due_date': str(timezone.localdate()), 'checklist': ['外观']}, format='json')
    assert response.status_code == 201
    task = InspectionTask.objects.get(pk=response.data['id'])
    assert action(worker, 'tasks', task, 'start').status_code == 404
    assert action(lead, 'tasks', task, 'assign', note='确认人员与任务后分派').status_code == 200
    assert action(worker, 'tasks', task, 'start').status_code == 200


def test_can_disable_plan_after_device_or_assignee_disabled(world):
    plan = InspectionPlan.objects.create(device=world['d1'], title='周期巡检',
        assignee=world['users']['inspector'], created_by=world['users']['manager'],
        period_days=7, next_due=timezone.localdate(), checklist=['外观'])
    world['d1'].is_active = False
    world['d1'].save()
    world['users']['inspector'].is_active = False
    world['users']['inspector'].save()
    cli = client(world['users']['manager'])
    assert cli.patch(f'/api/plans/{plan.pk}/', {'is_active': False}, format='json').status_code == 200
    assert cli.patch(f'/api/plans/{plan.pk}/', {'is_active': True}, format='json').status_code == 400
    plan.refresh_from_db()
    assert not plan.is_active


def test_invalid_export_filter_returns_validation_error(world):
    response = client(world['users']['manager']).get('/api/export/?device=not-an-id')
    assert response.status_code == 400


def test_scheduler_skips_invalid_assignee_and_generates_other_plan(world):
    invalid = InspectionPlan.objects.create(device=world['d1'], title='失效人员计划',
        assignee=world['users']['outsider'], created_by=world['users']['manager'],
        period_days=7, next_due=timezone.localdate(), checklist=['外观'])
    valid = InspectionPlan.objects.create(device=world['d1'], title='有效计划',
        assignee=world['users']['inspector'], created_by=world['users']['manager'],
        period_days=7, next_due=timezone.localdate(), checklist=['外观'])
    out, errors = io.StringIO(), io.StringIO()
    call_command('generate_tasks', stdout=out, stderr=errors)
    assert not InspectionTask.objects.filter(plan=invalid).exists()
    assert InspectionTask.objects.filter(plan=valid).count() == 1
    assert 'skipped 1' in out.getvalue() and f'Plan {invalid.pk}' in errors.getvalue()
    assert Audit.objects.filter(action='周期计划自动生成任务', object_id=valid.pk).exists()
    call_command('generate_tasks', stdout=out, stderr=errors)
    assert InspectionTask.objects.filter(plan=valid).count() == 1


def test_disabled_device_allows_confirmed_alert_resolution_without_order(world):
    lead, alert = client(world['users']['manager']), world['alert']
    assert action(lead, 'alerts', alert, 'confirm', note='已确认越限').status_code == 200
    device_url = f'/api/devices/{world["d1"].pk}/'
    assert client(world['users']['admin']).patch(device_url, {'is_active': False}, format='json').status_code == 200
    assert action(lead, 'alerts', alert, 'no_action', note=' ').status_code == 400
    result = action(lead, 'alerts', alert, 'no_action', note='设备已退役，登记后结束')
    assert result.status_code == 200
    assert result.data['status'] == 'closed' and result.data['resolution'] == 'no_action'
    assert result.data['confirmed_by'] == world['users']['manager'].pk
    assert action(lead, 'alerts', alert, 'false_positive', note='重复结束').status_code == 400


def test_dispatch_request_is_retryable_and_distinct_issues_stay_independent(world):
    lead, task = client(world['users']['manager']), world['task']
    task.status = 'review'
    task.save()
    data = dict(task=task.pk, device=task.device_id, title='问题复查', description='油位异常',
                assignee=task.assignee_id, due_date=str(task.due_date))
    def send(**changes):
        return lead.post('/api/orders/', {**data, **changes}, format='json')
    first = send(request_id='r01')
    retry = send(request_id='r01')
    assert first.status_code == 201 and retry.status_code == 200
    assert first.data['id'] == retry.data['id'] and len(retry.data['logs']) == 1
    assert send(request_id='r01', description='其他问题').status_code == 409
    assert send(request_id='r02', description='外观异常').status_code == 201
    assert send(description='旧版请求').status_code == 201
    assert send(description='旧版请求').status_code == 200
    assert lead.get('/api/orders/').data['count'] == 3


def test_draft_is_private_until_dispatch_and_not_overdue_today(world):
    lead, worker = client(world['users']['manager']), client(world['users']['inspector'])
    device = Device.objects.create(station=world['a'], name='未下发', code='A03')
    data = dict(device=device.id, title='未公开草稿', status='draft', assignee=world['users']['inspector'].id,
                due_date=str(timezone.localdate() - timedelta(days=1)), checklist=['外观'])
    result = lead.post('/api/tasks/', data, format='json')
    task_id = result.data['id']
    assert worker.get(f'/api/devices/{device.id}/').status_code == 404
    assert worker.get(f'/api/attachments/task/{task_id}/').status_code == 404
    assert worker.get('/api/tasks/').data['count'] == 1
    assert '未公开草稿' not in worker.get('/api/export/').content.decode('utf-8')
    assert lead.get('/api/audits/').data['results'][0]['action'] == '保存巡检草稿'
    for cli in [lead, worker]:
        stats = cli.get('/api/dashboard/').data
        assert stats['tasks_pending'] == 1 and stats['tasks_overdue'] == 0
        assert len(stats['recent_tasks']) == 1
    assert lead.post(f'/api/tasks/{task_id}/transition/', {'action': 'assign', 'note': '已确认'}).status_code == 200
    assert worker.get(f'/api/devices/{device.id}/').status_code == 200
    assert worker.get('/api/tasks/').data['count'] == 2


def test_cancelled_draft_remains_private_and_review_is_not_pending(world):
    lead, worker = client(world['users']['manager']), client(world['users']['inspector'])
    task = world['task']
    task.status = 'review'
    task.save()
    data = dict(device=task.device_id, title='已取消的草稿', status='draft', assignee=task.assignee_id,
                due_date=str(task.due_date), checklist=['外观'])
    task_id = lead.post('/api/tasks/', data, format='json').data['id']
    assert lead.post(f'/api/tasks/{task_id}/transition/', {'action': 'cancel', 'note': '取消'}).status_code == 200
    assert worker.get(f'/api/tasks/{task_id}/').status_code == 404
    stats = worker.get('/api/dashboard/').data
    assert (stats['tasks_pending'], stats['tasks_running'], stats['tasks_review']) == (0, 0, 1)
    assert stats['tasks_overdue'] == 0


def test_import_cursor_and_clock_span_across_gaps(world):
    cli = client(world['users']['manager'])
    path = f'/api/sources/{world["source"].pk}/'
    body = ''.join(f'2018-04-01 {hour:02}:00:00,1,2,3,4,5,6,31\n' for hour in [0, 2, 3, 4, 5, 6, 7])
    preview = cli.post(path + 'import/', {'file': csv_file(body), 'preview': '1'}).data
    assert preview['missing_hours'] == 1
    assert cli.post(path + 'import/', {'file': csv_file(body)}).status_code == 200
    assert cli.get(path + 'series/').data['cursor'] == '2018-04-01 00:00:00'
    def replay(**data):
        return cli.post(path + 'replay/', data, format='json')
    assert replay(mode='predict').status_code == 200
    for steps in [1.9, True, None, 0, 25, '1.0']:
        assert replay(mode='advance', steps=steps).status_code == 400
    result = replay(mode='advance', steps=6).data
    assert result['cursor'] == '2018-04-01 06:00:00'
    assert result['missing'] == ['2018-04-01 01:00:00']
    assert len(result['results']) == 5 and result['hours'] == 6
    assert replay(mode='advance', steps=6).data['hours'] == 1
    assert replay(mode='advance', steps=1).status_code == 400


def test_series_returns_active_rule_even_when_empty_and_batches_are_isolated(world):
    lead, source = client(world['users']['manager']), world['source']
    path = f'/api/sources/{source.pk}/'
    current = lead.get(path + 'series/').data
    assert current['rule']['version'] == 1 and current['threshold'] == 30
    assert lead.post(path + 'import/', {'file': csv_file('2018-04-01 00:00:00,1,2,3,4,5,6,35\n')}).status_code == 200
    for _ in range(2):
        assert lead.post(path + 'replay/', {'mode': 'seek', 'time': '2018-04-01 00:00:00'}).status_code == 200
    assert lead.get('/api/dashboard/').data['alerts_open'] == 1
    assert lead.get('/api/dashboard/?batch=all').data['alerts_open'] == 3
    assert lead.get('/api/alerts/?batch=current').data['count'] == 1
    assert lead.get('/api/alerts/').data['count'] == 3
    assert lead.post('/api/rules/', {'source': source.id, 'threshold': 25, 'description': '新版'}).status_code == 201
    updated = lead.get(path + 'series/').data
    assert (updated['rule']['version'], updated['rule']['description'], updated['threshold']) == (2, '新版', 25)


def test_order_source_filter_and_unmapped_devices(world):
    lead = client(world['users']['manager'])
    device = Device.objects.create(station=world['a'], name='未登记', code='A03')
    assert lead.get('/api/devices/?available_source=1').data['count'] == 1
    InspectionTask.objects.create(device=device, title='已提交', status='review', assignee=world['users']['inspector'],
                                  due_date=timezone.localdate(), created_by=world['users']['manager'])
    assert lead.get(f'/api/tasks/?dispatchable=1&device={device.id}').data['count'] == 1
    assert lead.get('/api/tasks/?dispatchable=1').data['count'] == 1
    assert lead.get(f'/api/tasks/?dispatchable=1&device={world["d1"].id}').data['count'] == 0


def test_invalid_notes_keep_task_in_review(world):
    task = world['task']
    task.status = 'review'
    task.save()
    lead = client(world['users']['manager'])
    for note in [None, '', '  ', True, 1, ['理由'], {}, 'a' * 3001]:
        assert action(lead, 'tasks', task, 'return', note=note).status_code == 400
    assert lead.get(f'/api/tasks/{task.pk}/').data['status'] == 'review'


def test_csv_errors_use_physical_lines_and_field_names(world):
    path = f'/api/sources/{world["source"].id}/import/'
    body = '2018-04-01 00:00:00,1,2,3,4,5,6,7\n\n2018-04-01 01:00:00,1,2,3,4,5,6,"x\ny"\n'
    body += '2018-04-01 02:00:00,1,NaN,3,4,5,6,7\n'
    cli = client(world['users']['manager'])
    result = cli.post(path, {'file': csv_file(body)})
    assert result.status_code == 400
    errors = result.data['rows']
    assert [(int(e['line']), e['error'].split()[0]) for e in errors] == [(4, 'OT'), (6, 'HULL')]
    assert cli.get('/api/sources/').data['results'][0]['row_count'] == 0


def test_report_scope_order_hours_and_admin_change_history(world):
    admin = client(world['users']['admin'])
    lead = client(world['users']['manager'])
    url = f'/api/devices/{world["d1"].pk}/'
    assert admin.patch(url, {'installation_location': '2号室'}, format='json').status_code == 200
    detail = admin.get('/api/audits/').data['results'][0]['detail']
    assert detail['before']['installation_location'] == '' and detail['after']['installation_location'] == '2号室'
    assert admin.get('/api/export/?kind=users').status_code == 200
    assert lead.get('/api/export/?kind=users').status_code == 403
    order = create_order(world)
    order.status = 'closed'
    order.closed_at = order.created_at + timedelta(minutes=90)
    order.save()
    stats = lead.get('/api/dashboard/', {'batch': 'all', 'due_by': str(timezone.localdate())}).data
    assert stats['orders_avg_hours'] == 1.5 and stats['orders_closed'] == 1
    earlier = lead.get('/api/dashboard/', {'batch': 'all', 'due_by': str(timezone.localdate() - timedelta(days=1))}).data
    assert earlier['orders_avg_hours'] is None and earlier['task_completion'] is None
    assert lead.get('/api/dashboard/?due_by=invalid').status_code == 400


def test_inspector_observation_is_scoped_and_does_not_confirm(world):
    worker, lead = client(world['users']['inspector']), client(world['users']['manager'])
    url = f'/api/alerts/{world["alert"].pk}/'
    assert client(world['users']['outsider']).post(url+'observe/', {'note': '跨站'}).status_code == 404
    assert worker.post(url+'observe/', {'note': '已记录现场观察'}).status_code == 201
    assert lead.get(url).data['status'] == 'new'
    assert lead.get(url+'observations/').data[0]['detail']['note'] == '已记录现场观察'
