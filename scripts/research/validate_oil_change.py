"""Compare one-hour oil temperature changes with the fixed oil-v1 validation run."""
import json
import sys
from pathlib import Path

from sklearn.ensemble import RandomForestRegressor

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT
sys.path.insert(0, str(APP / 'backend'))
from ops.forecasting import metrics, read_series


def compare():
    artifacts = APP / 'artifacts' / 'oil-v1'
    baseline = json.loads((artifacts / 'validation.json').read_text(encoding='utf-8'))['selected']
    params = json.loads((artifacts / 'results.json').read_text(encoding='utf-8'))['chosen_parameters']
    if any(params[key] != value for key, value in baseline['parameters'].items()):
        raise ValueError('原模型参数和验证记录不一致')
    results = {}
    for original in baseline['series']:
        name = original['series']
        frame, features, actual, start, stop = read_series(ROOT / 'research' / 'ett' / f'{name}.csv')
        train = features.index < start
        validation = (features.index >= start) & (features.index < stop)
        previous = features['OT_lag_1']
        changes = actual - previous
        model = RandomForestRegressor(**params)
        model.fit(features.loc[train], changes.loc[train])
        prediction = previous.loc[validation] + model.predict(features.loc[validation])
        threshold = float(frame.loc[frame.index < start, 'OT'].quantile(.95))
        results[name] = {
            'validation_start': str(start),
            'validation_end_exclusive': str(stop),
            'direct_forest': {key: original[key] for key in ('mae', 'rmse')},
            'persistence': metrics(actual.loc[validation], previous.loc[validation], threshold),
            'residual_forest': metrics(actual.loc[validation], prediction, threshold),
        }
    return {'parameters': params, 'series': results}


if __name__ == '__main__':
    report = compare()
    output = APP / 'verification' / 'oil-change-validation.json'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(output)
