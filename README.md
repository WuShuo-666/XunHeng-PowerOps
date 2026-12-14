# 巡衡 · XunHeng PowerOps

配电变压器巡检与异常预警系统。运维人员可以回放历史油温，查看下一小时的预测，核对提醒的触发依据，再指派巡检人员处理。工单关闭后，仍可从设备档案查到当时的读数、规则和复核记录。

[本地运行](#本地运行) · [试一次预测预警](#试一次预测预警) · [预测效果](#预测效果) · [开发与测试](docs/development.md) · [English](README.en.md)

![巡衡运行数据与预测页面。绿色实线为观测油温，橙色虚线为提前一小时的预测值。](docs/screenshots/forecast.png)

## 本地运行

准备好 **Docker Compose v2 或更新版本**和 **Python 3.10+**。Windows 用户可启动 Docker Desktop，使用 Linux 容器。首次构建需要联网下载镜像和依赖。仓库已包含两份小时序列和训练好的模型，无需在宿主机安装 MySQL、Redis 或 Node.js。

1. [下载 ZIP](https://github.com/WuShuo-666/XunHeng-PowerOps/archive/refs/heads/main.zip) 并完整解压，或用 Git 克隆仓库。
2. Windows 下双击 **`start-demo.cmd`**。也可在项目根目录运行 `python demo.py`，macOS 和 Linux 通常使用 `python3 demo.py`。
3. 等待终端提示启动完成，打开 [本地工作台](http://127.0.0.1:8080/)。选择「运维负责人」，再点「进入工作台」。

脚本会在本地生成独立的 `.env`，启动五个服务并初始化演示库。再次启动会保留已修改的记录。停止时运行 `docker compose stop`，下次运行 `docker compose start` 即可恢复。若 8080 端口已被占用，修改 `.env` 中的 `POWER_HTTP_PORT`，再运行启动脚本。

> 演示账号公开，服务仅绑定本机。使用模拟数据体验即可，请勿上传真实设备或人员资料。系统没有接入现场设备，演示阈值和预测结果不能用于现场故障判定。

## 试一次预测预警

下面的例子取自 ETTh2 历史序列，能复现一条提前一小时的提醒。

1. **运维负责人**打开「运行数据与预测」，选择「南区 1号变压器 · ETTh2」，把原始数据时间设为 `2018-05-16 11:00`，点击「从此时刻新建回放」。
2. 点击「下一小时风险」。12 时的预测值约为 **48.436**，高于当时的演示阈值 **47.329**。核对规则和触发依据，确认提醒，创建处理工单，执行人员选「陈宇」。
3. 退出后选择**巡检人员**，打开「处理工单」，开始执行并提交结果。
4. 换回**运维负责人**复核。可以退回补充，也可以复核通过。关单后只更新关联提醒，同一设备的其他提醒仍可单独处理。

| 提醒详情保留了触发时间和规则版本 | 工单详情可以回查来源和处理过程 |
| --- | --- |
| ![下一小时风险提醒与触发证据](docs/screenshots/alert.png) | ![已关闭工单与处理时间线](docs/screenshots/order.png) |

除了从提醒派工，也可直接从已提交的巡检任务派工。同一次巡检发现多处问题时，可分别建立工单。系统管理员维护账号、站房与设备，运维负责人和巡检人员按授权站房查看业务记录。

## 预测效果

模型用此前 168 小时内的油温、负荷和时间特征预测下一小时的油温。两条序列分别按时间顺序划分为 70% 训练、15% 验证和 15% 测试，每条测试集有 2,613 个时刻。下表为平均绝对误差（MAE），沿用 ETT 的原始 OT 尺度，越小越好。

| 序列 | 沿用当前值 | 沿用前一天同一小时 | 随机森林 |
| --- | ---: | ---: | ---: |
| ETTh1 | **0.4448** | 1.6957 | 0.4467 |
| ETTh2 | 0.9995 | 3.6548 | **0.4932** |

ETTh1 上，直接沿用当前值略好。ETTh2 上，随机森林降低了平均误差，但 10 次参考越限事件中只有 3 次提前一小时命中。上面的回放特意选择了一次命中，完整结果见[实验记录](artifacts/oil-v1/results.json)。

## 代码与数据

| 目录 | 内容 |
| --- | --- |
| [backend/ops](backend/ops) | Django REST Framework 接口、权限、巡检计划、回放与工单处理 |
| [frontend/src](frontend/src) | Vue 3、TypeScript、Element Plus、Pinia 和 ECharts |
| [compose.yaml](compose.yaml) | Nginx 前端、Django 后端、巡检调度、MySQL 和 Redis |
| [scripts/research](scripts/research) | 随机森林训练及油温变化量对照实验 |
| [artifacts/oil-v1](artifacts/oil-v1) | 固定模型、验证结果、逐小时预测和测试指标 |

演示站房、人员和工单均为模拟记录。ETTh1、ETTh2 两份 CSV 原样取自 Haoyi Zhou 等人的 [ETDataset](https://github.com/zhouhaoyi/ETDataset/tree/1d16c8f4f943005d613b5bc962e9eeb06058cf07/ETT-small)，保留了[原作者说明](research/ett/README.md)和 [CC BY-ND 4.0 许可](research/ett/LICENSE)。相关论文为 [Informer: Beyond Efficient Transformer for Long Sequence Time-Series Forecasting](https://arxiv.org/abs/2012.07436)（AAAI 2021）。数据集许可仅针对该数据集。
