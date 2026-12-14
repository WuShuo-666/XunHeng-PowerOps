# 开发与测试

[返回首页](../README.md)

## 分步启动

在仓库根目录运行以下命令，效果与首次运行 `python demo.py` 相同。已生成 `.env` 时跳过第一行。启动前请确认 Docker 已运行，且正在使用 Linux 容器。

```sh
python scripts/init_env.py --demo
docker compose up -d --build --wait --wait-timeout 240
docker compose exec -T backend python manage.py seed_demo
docker compose ps
```

在浏览器访问 [健康检查](http://127.0.0.1:8080/api/health/)。数据库可用时 `database` 为 `ok`，演示环境下 `demo` 为 `true`。第一次初始化会创建两个模拟站房、两台设备、五个演示用户和 34,840 条小时读数。默认入口只监听本机。启动失败可运行 `docker compose logs --tail=80 backend frontend` 查看原因。

| 角色 | 演示账号 | 可尝试的操作 |
| --- | --- | --- |
| 运维负责人 | `manager` | 回放数据、确认提醒、派工和复核 |
| 巡检人员 | `inspector` | 执行任务、提交检查记录、补充照片 |
| 系统管理员 | `admin` | 维护设备、站房和人员授权 |

登录页会自动填入演示口令 `local-demo-only`。另有 `manager2` 和 `inspector2` 用于检查跨站房的数据隔离。请保留首次生成的 `.env`，已有 MySQL 数据卷会沿用初次创建时的口令。关闭演示开关不会删除已经创建的演示账号。

## 从回放追到工单

- [process_point 和 add_alert](../backend/ops/services.py) 分开处理当前观测和下一小时预测。回放过同一时刻后再计算，已有证据不会重复写入。未关闭的同类提醒可累计新的触发记录。
- [OrderSerializer](../backend/ops/serializers.py) 校验工单来源和设备范围。[OrderView](../backend/ops/api.py) 在事务中检查当前状态，记录派工、提交、退回和验收。提交人不能复核自己的处理结果。
- [Records.vue](../frontend/src/views/Records.vue) 根据路由切换各类记录的筛选条件和表单。[AlertEvidence.vue](../frontend/src/components/AlertEvidence.vue) 展示触发时的规则及证据。
- [数据库结构](../database/schema.sql) 供查阅。启动应用时由 Django 自动迁移，不要在同一空库预先导入该 SQL。

## 测试

**后端**使用独立虚拟环境，建议 Python 3.12。安装 `mysqlclient` 时可能需要系统的 MySQL 客户端开发库。单元测试显式使用 SQLite。下面的命令从仓库根目录开始执行。

```sh
python -m pip install -r backend/requirements-dev.txt
cd backend
POWER_TEST_SQLITE=1 POWER_DEBUG=1 python -m pytest
```

PowerShell 中最后一行改为以下三行。建议在单独的终端中执行，避免测试变量影响后续命令。

```powershell
$env:POWER_TEST_SQLITE = '1'
$env:POWER_DEBUG = '1'
python -m pytest
```

**前端**使用 Node.js 24。在仓库根目录打开另一个终端。

```sh
cd frontend
npm ci --ignore-scripts
npm run test:unit
npm run build
```

**端到端测试和 HTTP 检查**会写入模拟巡检、附件和工单，请使用专门的本地演示库。启动演示后，在 `frontend` 下运行以下命令。默认访问本机 8080 端口，使用其他端口时请设置 `PLAYWRIGHT_BASE_URL` 并调整 `--base`。

```sh
npx playwright install chromium
npm run test:e2e
cd ..
python scripts/api_acceptance.py --base http://127.0.0.1:8080/api/
```

HTTP 检查需要上文的后端开发依赖。前端和接口检查的输出位于 `verification/`，该目录不纳入版本控制。

## 重新训练

在已安装后端依赖的环境中，从仓库根目录运行 `python scripts/research/train_oil_forecast.py`。结果默认写入 `experiments/oil-v1/`，保留随仓库发布的模型。脚本按目标时间切分每条序列，在验证段比较 8 组随机森林参数，选定参数后在训练段和验证段上重训，再评估测试段。

发布版的逐时预测文件只保留演示初始化需要的目标时刻和随机森林预测值。完整训练脚本还会输出观测值与两种基线。另可运行 `python scripts/research/validate_oil_change.py`，查看改为预测油温变化量后的验证误差。

演示初始化根据 [results.json](../artifacts/oil-v1/results.json) 校验模型与数据的 SHA-256。请只加载可信来源的 joblib 模型。
