from balloon_tracker.config import Config
from balloon_tracker.follow import BalloonFollower, Status
from balloon_tracker.types import Detection

FRAME = (640, 480)
DT = 1 / 30


def det(cx, cy, size=100, conf=0.9):
    return Detection(cx - size / 2, cy - size / 2, size, size, conf, "test")


def follower(**overrides):
    cfg = Config().follow
    for k, v in overrides.items():
        setattr(cfg, k, v)
    return BalloonFollower(cfg, FRAME)


def feed(f, frames, start_t=0.0):
    """frames: list of lists of detections. Returns (states, next_t)."""
    t = start_t
    states = []
    for dets in frames:
        states.append(f.update(dets, t))
        t += DT
    return states, t


def start_following(f, cx=320, cy=240):
    states, t = feed(f, [[det(cx, cy)]] * f.cfg.frames_to_start)
    assert states[-1].status is Status.FOLLOWING
    return t


def test_starts_in_searching():
    states, _ = feed(follower(), [[]])
    assert states[0].status is Status.SEARCHING
    assert states[0].aim_point is None


def test_needs_several_sightings_before_following():
    f = follower(frames_to_start=4, window=6)
    states, _ = feed(f, [[det(320, 240)]] * 3)
    assert states[-1].status is Status.SEARCHING
    states, _ = feed(f, [[det(320, 240)]], start_t=3 * DT)
    assert states[-1].status is Status.FOLLOWING


def test_a_single_flicker_does_not_start_following():
    f = follower(frames_to_start=4, window=6)
    frames = [[det(320, 240)], [], [], [], [det(320, 240)], [], [], []]
    states, _ = feed(f, frames)
    assert all(s.status is Status.SEARCHING for s in states)


def test_flickers_in_different_places_do_not_add_up():
    f = follower(frames_to_start=4, window=6)
    frames = [[det(100, 100)], [det(540, 380)], [det(100, 380)], [det(540, 100)], [det(320, 60)]]
    states, _ = feed(f, frames)
    assert all(s.status is Status.SEARCHING for s in states)


def test_aim_point_follows_a_moving_balloon():
    f = follower()
    t = start_following(f, 200, 240)
    frames = [[det(200 + 6 * i, 240)] for i in range(1, 40)]
    states, _ = feed(f, frames, start_t=t)
    last = states[-1]
    assert last.status is Status.FOLLOWING
    true_x = 200 + 6 * 39
    assert abs(last.aim_point[0] - true_x) < 15
    assert abs(last.aim_point[1] - 240) < 6


def test_short_dropout_keeps_following():
    f = follower(lost_after_frames=6)
    t = start_following(f)
    states, _ = feed(f, [[]] * 3, start_t=t)
    assert states[-1].status is Status.FOLLOWING


def test_becomes_lost_after_enough_missed_frames():
    f = follower(lost_after_frames=6)
    t = start_following(f)
    states, _ = feed(f, [[]] * 6, start_t=t)
    assert states[-1].status is Status.LOST
    assert states[-1].aim_point is None


def test_goes_back_to_searching_after_being_lost_for_a_while():
    f = follower(lost_after_frames=6, search_after_seconds=2.0)
    t = start_following(f)
    states, t = feed(f, [[]] * 6, start_t=t)
    assert states[-1].status is Status.LOST
    states, _ = feed(f, [[]] * 70, start_t=t)  # about 2.3 s
    assert states[-1].status is Status.SEARCHING


def test_picks_the_balloon_up_again_when_it_comes_back_while_lost():
    f = follower(lost_after_frames=6)
    t = start_following(f)
    states, t = feed(f, [[]] * 6, start_t=t)
    assert states[-1].status is Status.LOST
    states, _ = feed(f, [[det(330, 245)]], start_t=t)
    assert states[-1].status is Status.FOLLOWING


def test_ignores_a_far_away_jump_while_following():
    f = follower()
    t = start_following(f, 100, 100)
    states, _ = feed(f, [[det(600, 420)]], start_t=t)
    assert states[-1].status is Status.FOLLOWING
    assert states[-1].aim_point[0] < 200


def test_prefers_the_detection_nearest_the_followed_balloon():
    f = follower()
    t = start_following(f, 300, 240)
    states, _ = feed(f, [[det(560, 100, conf=0.99), det(305, 242, conf=0.6)]] * 5, start_t=t)
    assert abs(states[-1].aim_point[0] - 305) < 10


def test_prediction_points_ahead_of_a_moving_balloon():
    f = follower()
    t = start_following(f, 150, 240)
    states, _ = feed(f, [[det(150 + 8 * i, 240)] for i in range(1, 30)], start_t=t)
    last = states[-1]
    assert last.predicted_point[0] > last.aim_point[0]


def test_state_reports_box_and_confidence_while_following():
    f = follower()
    t = start_following(f)
    states, _ = feed(f, [[det(320, 240, size=120, conf=0.77)]], start_t=t)
    s = states[-1]
    assert s.box is not None
    assert abs(s.box.w - 120) < 25
    assert abs(s.confidence - 0.77) < 0.15
