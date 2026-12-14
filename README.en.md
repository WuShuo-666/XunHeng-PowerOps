# XunHeng PowerOps

[中文说明](README.md)

XunHeng is a Chinese-language web app for distribution transformer inspections. It replays hourly measurements, forecasts the next hour's oil temperature and records why an alert was raised. A manager can assign a work order from an alert or an inspection, review the result and trace it back to the source.

![Observed oil temperature and one-hour forecasts](docs/screenshots/forecast.png)

## Run locally

Start Docker with Compose v2 or newer and Linux containers. With Python 3.10+ installed, run `python demo.py` in the repository root or double-click `start-demo.cmd` on Windows. Use `python3` if needed. The first build downloads dependencies. The two datasets and fitted models are included.

Open [the dashboard](http://127.0.0.1:8080/) once the script finishes. Select **运维负责人** (manager), then **进入工作台** (sign in). Under **运行数据与预测**, choose ETTh2, enter `2018-05-16 11:00` and click **从此时刻新建回放** to reproduce a forecast alert. The other roles are **巡检人员** (inspector) and **系统管理员** (administrator).

Run `docker compose stop` to stop the services and `docker compose start` to resume. Keep the demo on localhost. It uses public credentials and simulated assets. It has no connection to field equipment.

## Forecasts and data

The random forest uses historical loads and temperatures to forecast OT one hour ahead. On the held-out ETTh1 series, carrying the latest value forward gave a slightly lower MAE. On ETTh2 the model reduced MAE from 0.9995 to 0.4932 and predicted 3 of 10 threshold events one hour early. These are historical threshold crossings, not verified equipment failures. See [full results](artifacts/oil-v1/results.json).

Unmodified ETTh1 and ETTh2 data come from Haoyi Zhou et al., [ETDataset](https://github.com/zhouhaoyi/ETDataset/tree/1d16c8f4f943005d613b5bc962e9eeb06058cf07/ETT-small), under [CC BY-ND 4.0](research/ett/LICENSE). See the [original dataset notes](research/ett/README.md) and [Informer paper](https://arxiv.org/abs/2012.07436).
