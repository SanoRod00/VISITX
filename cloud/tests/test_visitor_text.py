"""Published stops never carry a CHECK note or a [PLACEHOLDER] to visitors."""

from __future__ import annotations

from app.main import PublishedStop, for_visitors


def test_for_visitors():
    assert for_visitors("You are in the hall.  The guide is here.") == \
        "You are in the hall.  The guide is here."            # unchanged
    assert for_visitors("A map. CHECK: say which wall. The exit is [EXIT]. Stay calm!") == \
        "A map. Stay calm!"


def test_published_stop_is_cleaned():
    stop = PublishedStop(
        ref="hack-3", position=3, title="Stage",
        text="This is the stage. The judges sit at [JUDGES POSITION].",
        simpleText="Exit: [EXIT LOCATION].",
        audioDescription="CHECK: describe the stage. People sit facing it.",
        sensoryNote="A quieter spot is [QUIET SPOT].",
        touchNote=None,
        pictureSteps="Walk to the stage.\nStand at [STAGE POSITION].",
    )
    assert stop.text == "This is the stage."
    assert stop.simpleText == ""
    assert stop.audioDescription == "People sit facing it."
    assert stop.sensoryNote == ""
    assert stop.touchNote is None
    assert stop.pictureSteps == ["Walk to the stage."]
