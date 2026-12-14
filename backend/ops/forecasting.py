"""Causal one-hour forecasting; all feature indices precede the target time."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, confusion_matrix

from .constants import FIELDS, LOAD_FIELDS


def features(frame: pd.DataFrame) -> pd.DataFrame:
    """Rows indexed by target time tau; only observations <= tau-1h are used."""
    if not frame.index.is_unique or not frame.index.is_monotonic_increasing:
        raise ValueError('时间必须唯一且递增')
    if len(frame) > 1 and not (frame.index.to_series().diff().dropna() == pd.Timedelta(hours=1)).all():
        raise ValueError('历史窗口必须逐小时连续')
    out = pd.DataFrame(index=frame.index)
    for lag in [1, 2, 3, 24, 48, 168]:
        out[f'OT_lag_{lag}'] = frame.OT.shift(lag)
    for name in LOAD_FIELDS:
        for lag in [1, 2, 24]:
            out[f'{name}_lag_{lag}'] = frame[name].shift(lag)
    for window in [6, 24]:
        out[f'OT_mean_{window}'] = frame.OT.shift(1).rolling(window, min_periods=window).mean()
    out['OT_change'] = frame.OT.shift(1) - frame.OT.shift(2)
    out['target_hour'] = frame.index.hour
    out['target_weekday'] = frame.index.dayofweek
    return out


def metrics(actual, predicted, threshold: float) -> dict:
    actual, predicted = np.asarray(actual), np.asarray(predicted)
    tn, fp, fn, tp = confusion_matrix(actual > threshold, predicted > threshold, labels=[False, True]).ravel()
    precision = float(tp / (tp + fp)) if tp + fp else None
    recall = float(tp / (tp + fn)) if tp + fn else None
    f1 = float(2 * tp / (2 * tp + fp + fn)) if 2 * tp + fp + fn else None
    # Exclude left-censored events already above threshold at the evaluation boundary.
    reference_starts = np.flatnonzero((actual > threshold) & np.r_[False, actual[:-1] <= threshold])
    return {'mae': float(mean_absolute_error(actual, predicted)),
            'rmse': float(np.sqrt(mean_squared_error(actual, predicted))), 'samples': len(actual),
            'threshold_precision': precision, 'threshold_recall': recall, 'threshold_f1': f1,
            'confusion': {'tn': int(tn), 'fp': int(fp), 'fn': int(fn), 'tp': int(tp)},
            'reference_events': len(reference_starts),
            'events_predicted_one_hour_before': int(sum(predicted[i] > threshold for i in reference_starts))}


def read_series(path: Path):
    frame = pd.read_csv(path, parse_dates=['date']).set_index('date')
    if list(frame.columns) != FIELDS or not np.isfinite(frame.to_numpy()).all():
        raise ValueError(f'数据字段或数值异常: {path.name}')
    x = features(frame)
    eligible = x.notna().all(axis=1) & frame.OT.notna()
    b1, b2 = frame.index[int(.70 * len(frame))], frame.index[int(.85 * len(frame))]
    return frame, x.loc[eligible], frame.OT.loc[eligible], b1, b2


def train_experiment(data_dir: Path, output: Path):
    if (output / 'results.json').exists():
        raise ValueError('此实验已有结果，不覆盖已查看的测试集成绩；请保留原实验。')
    output.mkdir(parents=True, exist_ok=True)
    datasets = {name: read_series(data_dir / f'{name}.csv') for name in ['ETTh1', 'ETTh2']}
    grid = [{'n_estimators': n, 'max_depth': d, 'min_samples_leaf': leaf}
            for n in [100, 200] for d in [8, None] for leaf in [2, 5]]
    fixed = dict(criterion='squared_error', max_features=1.0, min_samples_split=2,
                 bootstrap=True, random_state=42, n_jobs=1)
    trials = []
    for params in grid:
        results = []
        for name, (frame, x, y, b1, b2) in datasets.items():
            start = time.perf_counter()
            model = RandomForestRegressor(**fixed, **params)
            model.fit(x.loc[x.index < b1], y.loc[y.index < b1])
            mask = (x.index >= b1) & (x.index < b2)
            pred = model.predict(x.loc[mask])
            result = {'series': name, 'mae': float(mean_absolute_error(y.loc[mask], pred)),
                      'rmse': float(np.sqrt(mean_squared_error(y.loc[mask], pred))),
                      'seconds': time.perf_counter() - start}
            results.append(result)
            print(json.dumps({'phase': 'validation', 'parameters': params, **result}), flush=True)
        trials.append({'parameters': params, 'series': results,
                       'mae': float(np.mean([r['mae'] for r in results])),
                       'rmse': float(np.mean([r['rmse'] for r in results]))})
    best = min(trials, key=lambda r: (r['mae'], r['rmse'], r['parameters']['n_estimators'],
                                     r['parameters']['max_depth'] or 10**9, -r['parameters']['min_samples_leaf']))
    (output / 'validation.json').write_text(json.dumps({'trials': trials, 'selected': best}, indent=2), encoding='utf-8')
    report = {'feature_version': 'causal-hourly-v1', 'chosen_parameters': {**fixed, **best['parameters']},
              'selection': 'mean validation MAE across both series; test never used for selection', 'series': {}}
    for name, (frame, x, y, b1, b2) in datasets.items():
        start = time.perf_counter()
        model = RandomForestRegressor(**report['chosen_parameters'])
        model.fit(x.loc[x.index < b2], y.loc[y.index < b2])
        train_seconds = time.perf_counter() - start
        test = x.loc[x.index >= b2]
        actual = y.loc[test.index]
        start = time.perf_counter()
        predicted = model.predict(test)
        predict_seconds = time.perf_counter() - start
        threshold = float(frame.loc[frame.index < b1, 'OT'].quantile(.95, interpolation='linear'))
        stored = {'model': model, 'features': list(x.columns), 'feature_version': report['feature_version'],
                  'series': name, 'threshold': threshold, 'training_cutoff': (b2 - pd.Timedelta(hours=1)).isoformat(),
                  'data_sha256': hashlib.sha256((data_dir / f'{name}.csv').read_bytes()).hexdigest()}
        model_path = output / f'{name}.joblib'
        joblib.dump(stored, model_path)
        values = pd.DataFrame({'actual': actual, 'random_forest': predicted,
                               'persistence': frame.OT.shift(1).loc[test.index],
                               'previous_day': frame.OT.shift(24).loc[test.index]})
        values.index.name = 'target_time'
        values.to_csv(output / f'{name}_test_predictions.csv')
        comparison = {method: metrics(actual, values[method], threshold)
                      for method in ['random_forest', 'persistence', 'previous_day']}
        monthly = {str(month): {method: metrics(v.actual, v[method], threshold)
                               for method in comparison} for month, v in values.groupby(values.index.to_period('M'))}
        report['series'][name] = {'raw_rows': len(frame), 'feature_rows': len(x),
            'train_rows': int(sum(x.index < b1)), 'validation_rows': int(sum((x.index >= b1) & (x.index < b2))),
            'test_rows': len(test), 'test_coverage': len(test) / sum(frame.index >= b2),
            'validation_start': b1.isoformat(), 'test_start': b2.isoformat(),
            'test_end': test.index[-1].isoformat(), 'threshold': threshold, 'threshold_unit': 'original OT scale',
            'train_seconds': train_seconds, 'test_batch_predict_seconds': predict_seconds,
            'model_bytes': model_path.stat().st_size, 'model_sha256': hashlib.sha256(model_path.read_bytes()).hexdigest(),
            'data_sha256': stored['data_sha256'], 'comparison': comparison, 'monthly': monthly}
        print(json.dumps({'phase': 'test', 'series': name, 'comparison': comparison}), flush=True)
    import platform, sklearn
    report['environment'] = {'python': platform.python_version(), 'platform': platform.platform(),
                             'sklearn': sklearn.__version__, 'pandas': pd.__version__, 'numpy': np.__version__}
    (output / 'results.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    return report


def predict_next(history: pd.DataFrame, bundle: dict) -> dict:
    if len(history) < 168:
        raise ValueError('至少需要连续168小时历史数据')
    if history.index[-1] < pd.Timestamp(bundle['training_cutoff']):
        raise ValueError('回放时刻早于模型训练截止时间，拒绝使用未来训练数据')
    target = history.index[-1] + pd.Timedelta(hours=1)
    extended = history.reindex(history.index.append(pd.DatetimeIndex([target])))
    row = features(extended).iloc[[-1]][bundle['features']]
    if row.isna().any().any():
        raise ValueError('历史窗口包含缺失数据')
    return {'target_time': target.strftime('%Y-%m-%d %H:%M:%S'),
            'source_time': history.index[-1].strftime('%Y-%m-%d %H:%M:%S'),
            'value': float(bundle['model'].predict(row)[0]), 'threshold': bundle['threshold']}
