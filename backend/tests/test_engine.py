import itertools

import pytest

from app.engine import WEIGHTS, crops, recommend, states
from app.schemas import FarmInput, Goal, Irrigation, Season, Soil


def farm(**kw):
    return FarmInput(**({"state": "MP", "soil": "black", "season": "rabi", "irrigation": "rainfed", "goal": "low_water"} | kw))


def names(**kw):
    return [c.id for c in recommend(farm(**kw))[0]]


def test_dataset():
    assert len(crops()) >= 20 and len(states()) == 30 and sum(WEIGHTS.values()) == 100


# Well-known pairings: if these break, the scoring is wrong whatever the code says.
@pytest.mark.parametrize("expected,kw", [
    ("chickpea", {}),
    ("wheat", dict(state="PB", soil="alluvial", irrigation="assured", goal="max_yield")),
    ("rice", dict(state="WB", soil="alluvial", season="kharif", irrigation="assured", goal="max_yield")),
    ("bajra", dict(state="RJ", soil="sandy", season="kharif")),
    ("soybean", dict(season="kharif", goal="max_yield")),
    ("cotton", dict(state="GJ", season="kharif", irrigation="assured", goal="high_value")),
    ("mustard", dict(state="RJ", soil="sandy", irrigation="limited")),
    ("groundnut", dict(state="AP", soil="red", season="kharif", irrigation="limited", goal="high_value")),
])
def test_known_pairings_are_in_top_three(expected, kw):
    assert expected in names(**kw)[:3]


def test_rainfed_desert_never_suggests_thirsty_crops():
    assert not {"rice", "sugarcane", "banana"} & set(names(state="RJ", soil="sandy", season="kharif", goal="max_yield"))


def test_ph_and_rotation_change_scores():
    score = lambda **kw: next(c.score for c in recommend(farm(**kw), 50)[0] if c.id == "chickpea")
    assert score(ph=4.5) < score(ph=7) == score()
    assert score(previous_crop="chickpea") < score() < score(previous_crop="soybean") + 1
    assert score(previous_crop="rice") >= score()


def test_every_input_combination_is_valid():
    for st, so, se, ir, go in itertools.product(states(), Soil, Season, Irrigation, Goal):
        ranked, _ = recommend(FarmInput(state=st, soil=so, season=se, irrigation=ir, goal=go))
        assert len(ranked) == 5
        assert [c.score for c in ranked] == sorted((c.score for c in ranked), reverse=True)
        assert all(0 <= c.yield_quintal_per_acre[0] <= c.yield_quintal_per_acre[1] for c in ranked)
