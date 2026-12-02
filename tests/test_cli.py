from djlib.cli import STAGES, app


def test_every_stage_is_registered():
    registered = {c.name for c in app.registered_commands}
    assert registered == set(STAGES)
