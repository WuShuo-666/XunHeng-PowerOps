"""Exercise real MySQL-backed HTTP workflow. Stores no credentials or tokens in reports."""
import json
import argparse
import io
import time
from pathlib import Path

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--base', default='http://127.0.0.1:8080/api/')
parser.add_argument('--output', default='api-acceptance.json')
parser.add_argument('--timeout', type=int, default=40)
args = parser.parse_args()
BASE = args.base.rstrip('/') + '/'
evidence = []


def call(session, method, path, expected=200, **kwargs):
    started = time.perf_counter()
    response = session.request(method, BASE + path, timeout=args.timeout, **kwargs)
    evidence.append({'method': method, 'path': path, 'status': response.status_code,
                     'seconds': round(time.perf_counter() - started, 4)})
    assert response.status_code == expected, (path, response.status_code, response.text[:300])
    content_type = response.headers.get('Content-Type', '')
    if 'json' in content_type:
        return response.json()
    return response.content if content_type.startswith('image/') else response.text


sessions = {}
for name in ['admin', 'manager', 'manager2', 'inspector', 'inspector2']:
    session = requests.Session()
    response = session.post(BASE + 'auth/login/', json={'username': name, 'password': 'local-demo-only'}, timeout=args.timeout)
    response.raise_for_status()
    session.headers['Authorization'] = 'Bearer ' + response.json()['access']
    sessions[name] = session
    for path in ['me/', 'devices/', 'tasks/', 'sources/', 'alerts/', 'orders/', 'dashboard/']:
        call(session, 'GET', path)
    print(f'{name}: authenticated reads checked', flush=True)

lead, worker = sessions['manager'], sessions['inspector']
devices = call(lead, 'GET', 'devices/')['results']
device = next(d for d in devices if d['code'] == 'TR-001')
person = next(p for p in call(lead, 'GET', 'people/') if p['display_name'] == '陈宇')
task = call(lead, 'POST', 'tasks/', 201, json={'device': device['id'], 'title': '接口验收 · 巡检与处置',
    'assignee': person['id'], 'due_date': time.strftime('%Y-%m-%d'), 'checklist': ['外观核查', '记录核查']})
task_path = f'tasks/{task["id"]}/transition/'
call(worker, 'POST', task_path, json={'action': 'start'})
photo = io.BytesIO()
Image.new('RGB', (16, 16), color=(45, 120, 100)).save(photo, format='PNG')
attachment = call(worker, 'POST', f'attachments/task/{task["id"]}/', 201,
    files={'file': ('acceptance.png', photo.getvalue(), 'image/png')})
photo_path = f'attachment/{attachment["id"]}/'
for viewer in [worker, lead]:
    downloaded = call(viewer, 'GET', photo_path)
    with Image.open(io.BytesIO(downloaded)) as decoded:
        assert decoded.format == 'JPEG' and decoded.size == (16, 16)
call(sessions['inspector2'], 'GET', photo_path, 404)
call(worker, 'POST', task_path, json={'action': 'submit', 'checks': {'外观核查': 'pass', '记录核查': 'issue'}, 'note': '模拟检查发现需复核记录'})
call(lead, 'POST', task_path, json={'action': 'return', 'note': '请补充检查依据'})
call(worker, 'POST', task_path, json={'action': 'submit', 'checks': {'外观核查': 'pass', '记录核查': 'issue'}, 'note': '已补充模拟核查说明'})
call(lead, 'POST', task_path, json={'action': 'approve', 'note': '复核通过，转工单处理'})
order = call(lead, 'POST', 'orders/', 201, json={'device': device['id'], 'task': task['id'],
    'title': '接口验收 · 处理工单', 'description': '验证人工确认、处理反馈与复核流程', 'assignee': person['id'], 'due_date': time.strftime('%Y-%m-%d')})
order_path = f'orders/{order["id"]}/transition/'
call(worker, 'POST', order_path, json={'action': 'start', 'note': '开始模拟处理'})
call(worker, 'POST', order_path, json={'action': 'submit', 'note': '已完成模拟处理并提交结果'})
closed = call(lead, 'POST', order_path, json={'action': 'approve', 'note': '独立复核通过'})
assert closed['status'] == 'closed'
print('Inspection, protected photo and independent work-order approval checked', flush=True)
call(sessions['manager2'], 'GET', f'devices/{device["id"]}/', 404)
call(sessions['inspector2'], 'GET', f'tasks/{task["id"]}/', 404)
call(lead, 'GET', 'export/?kind=tasks')
call(lead, 'GET', 'export/?kind=orders')
sources = call(lead, 'GET', 'sources/')['results']
for source in sources:
    call(lead, 'GET', f'sources/{source["id"]}/series/')
    result = call(lead, 'POST', f'sources/{source["id"]}/replay/', json={'mode': 'predict'})
    assert result['results'][0]['prediction'] is not None, result
    print(f'{source["series_key"]}: inference checked', flush=True)

output = ROOT / 'verification'
output.mkdir(exist_ok=True)
(output / args.output).write_text(json.dumps({'application': 'xunheng-powerops', 'base': BASE, 'checks': evidence,
    'requests': len(evidence), 'task': task['id'], 'order': order['id'], 'workflow': 'completed',
    'scope': 'real HTTP API and MySQL only; not browser UI acceptance'}, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'requests': len(evidence), 'workflow': 'completed', 'task': task['id'], 'order': order['id']}, ensure_ascii=False))
