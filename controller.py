"""Edit control() to test another policy. Inputs and outputs are SI."""

from math import atan2, cos, sin, hypot, dist


def clip(x, limit):
    return max(-limit, min(limit, x))


def control(state, target, manual=None):
    """Return forward force (N), upward force (N), CCW yaw torque (N m).
    state['p'] and target are [east, north, depth]. yaw=0 faces east.
    Manual input is (forward, turn_left, dive) in [-1,1].
    """
    x, y, depth = state["p"]
    yaw = state["yaw"]
    vx, vy, vz = state["v"]  # world ENU
    speed = cos(yaw) * vx + sin(yaw) * vy
    if manual is None:
        dx, dy = target[0] - x, target[1] - y
        heading = atan2(dy, dx) - yaw
        err = atan2(sin(heading), cos(heading))
        r = hypot(dx, dy)
        forward = min(1.85, 0.58 * r) * max(0, cos(err)) ** 3
        turn = clip(1.65 * err, 1.1) if r > 0.15 else 0
        up = clip(0.75 * (depth - target[2]), 0.86)
    else:
        forward, turn, down = manual
        forward, turn, up = 1.8 * forward, 1.1 * turn, -0.85 * down
    up = min(up, depth - 0.6)
    up = max(up, depth - 16.9)
    return (
        clip(290 * (forward - speed) + 25 * forward + 18 * forward * abs(forward), 220),
        clip(390 * (up - vz) + 90 * up + 160 * up * abs(up), 255),
        clip(85 * (turn - state["rate"]), 65),
    )


def reached(state, target):
    return dist(state["p"], target) < 0.25 and hypot(*state["v"]) < 0.16
