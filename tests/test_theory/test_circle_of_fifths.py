"""Circle of fifths order: https://en.wikipedia.org/wiki/Circle_of_fifths"""

from caspian.theory.circle_of_fifths import distance, is_major_third_cycle, pitch_at, position

C, G, D, E, F, AB, B, EB = 0, 7, 2, 4, 5, 8, 11, 3


def test_order_clockwise_from_c():
    assert [pitch_at(i) for i in range(12)] == [0, 7, 2, 9, 4, 11, 6, 1, 8, 3, 10, 5]
    assert position(G) == 1 and position(F) == 11


def test_distance():
    assert distance(C, G) == 1
    assert distance(C, F) == 1
    assert distance(C, 6) == 6  # F#: the far side
    # Keys a major third apart are four steps apart: a triangle.
    assert distance(B, G) == distance(G, EB) == distance(EB, B) == 4


def test_major_third_cycle():
    assert is_major_third_cycle({B, G, EB}) == frozenset({B, G, EB})
    assert is_major_third_cycle({C, E, AB, D}) == frozenset({C, E, AB})
    assert is_major_third_cycle({C, G, D}) is None
