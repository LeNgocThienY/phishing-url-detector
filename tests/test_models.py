import pickle

from phishdet.models import build


def test_xgb_pickles_booster_as_json(tiny_dataset):
    model = build("xgb_features").fit(tiny_dataset.url.tolist(), tiny_dataset.label.to_numpy())
    xgb_step = model.steps[-1][1]
    state = xgb_step.__getstate__()
    assert "_Booster" not in state and state["_booster_json"].startswith(b"{")
    restored = pickle.loads(pickle.dumps(model))
    urls = tiny_dataset.url.tolist()[:5]
    assert (restored.predict_proba(urls) == model.predict_proba(urls)).all()
