import numpy as np
import pandas as pd
import pytest
from ops.forecasting import FIELDS, features, metrics


def series():
    index = pd.date_range('2018-01-01', periods=200, freq='h')
    return pd.DataFrame({name: np.arange(200, dtype=float) for name in FIELDS}, index=index)


def test_future_values_cannot_change_past_features():
    frame = series()
    before = features(frame).loc[frame.index[180]]
    frame.loc[frame.index[180]:, :] = 99999
    after = features(frame).loc[frame.index[180]]
    pd.testing.assert_series_equal(before, after)
    assert before['OT_lag_1'] == 179
    assert before['OT_lag_24'] == 156
    assert before['OT_lag_168'] == 12
    assert before['OT_mean_6'] == np.mean(np.arange(174, 180))


def test_hourly_gap_is_not_silently_compressed():
    with pytest.raises(ValueError, match='连续'):
        features(series().drop(series().index[100]))


def test_no_positive_events_is_not_perfect_recall():
    result = metrics([1, 2, 3], [1, 2, 3], 99)
    assert result['threshold_recall'] is None and result['reference_events'] == 0


def test_left_censored_event_excluded():
    result = metrics([10, 11, 2, 12], [9, 10, 3, 11], 5)
    assert result['reference_events'] == 1
