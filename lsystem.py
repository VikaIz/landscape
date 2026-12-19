import numpy as np


def expand_lsystem(axiom, rules, iterations):
    current = axiom
    for _ in range(iterations):
        next_str = "".join(rules.get(char, char) for char in current)
        current = next_str
    return current


def rotate_axis(vec, axis, angle_deg):
    a = np.radians(angle_deg)
    c, s = np.cos(a), np.sin(a)
    axis = np.array(axis, dtype=float)
    axis = axis / np.linalg.norm(axis)
    return (vec * c + np.cross(axis, vec) * s + axis * np.dot(axis, vec) * (1 - c))


def interpret_3d(commands, start_pos=None, length=0.5, radius=0.08, angle=25.0,
                 shrink=0.75, radius_shrink=0.5, rng=None):
    if rng is None:
        rng = np.random.default_rng(0) 

    segments = []
    tips = []
    if start_pos is None:
        start_pos = np.array([0.0, 0.0, 0.0])
    else:
        start_pos = np.array(start_pos, dtype=float)

    pos = start_pos.copy()
    direction = np.array([0.0, 1.0, 0.0])
    cur_length = length
    cur_radius = radius
    stack = []
    depth = 0

    for cmd in commands:
        if cmd == 'F':
            new_pos = pos + direction * cur_length
            segments.append((pos.copy(), new_pos.copy(), cur_radius, depth))
            pos = new_pos
            cur_length *= shrink
            cur_radius *= radius_shrink

            bend_amount = 2.0 + depth * 1.5
            direction = rotate_axis(direction, [1, 0, 0], rng.uniform(-bend_amount, bend_amount))
            direction = rotate_axis(direction, [0, 0, 1], rng.uniform(-bend_amount, bend_amount))
            gravity = 0.8 + depth * 0.8
            direction = rotate_axis(direction, [1, 0, 0], gravity)

        elif cmd == '+':
            direction = rotate_axis(direction, [1, 0, 0], angle)
        elif cmd == '-':
            direction = rotate_axis(direction, [1, 0, 0], -angle)
        elif cmd == '&':
            direction = rotate_axis(direction, [0, 0, 1], angle)
        elif cmd == '^':
            direction = rotate_axis(direction, [0, 0, 1], -angle)
        elif cmd == '\\':
            direction = rotate_axis(direction, [0, 1, 0], angle)
        elif cmd == '/':
            direction = rotate_axis(direction, [0, 1, 0], -angle)

        elif cmd == '[':
            stack.append((pos.copy(), direction.copy(), cur_length, cur_radius, depth))
            depth += 1
            roll = rng.uniform(-35, 35)
            pitch = rng.uniform(-25, 25)
            yaw = rng.uniform(-30, 30)
            direction = rotate_axis(direction, [0, 0, 1], roll)
            direction = rotate_axis(direction, [1, 0, 0], pitch)
            direction = rotate_axis(direction, [0, 1, 0], yaw)

        elif cmd == ']':
            tips.append((pos.copy(), cur_radius))
            pos, direction, cur_length, cur_radius, depth = stack.pop()

    return segments, tips
