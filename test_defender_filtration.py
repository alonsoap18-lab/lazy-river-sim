from core.defender_filtration import STANDARD_MODELS, screen_defender


def test_nya_screen_uses_published_recommended_capacity() -> None:
    large = STANDARD_MODELS[-1]
    result = screen_defender(8054 / 4, large)
    assert result.required_active == 4
    assert result.installed_with_one_spare == 5
    assert result.within_recommended_range
    assert 2 * large.maximum_m3_h < 8054 / 4
    assert result.one_out_capacity_m3_h >= 8054 / 4


def test_small_flow_flags_minimum_operating_range() -> None:
    result = screen_defender(20, STANDARD_MODELS[-1])
    assert result.required_active == 1
    assert not result.within_recommended_range
