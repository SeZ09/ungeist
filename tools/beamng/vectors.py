"""Small vector helpers."""
import math


def dot(a, b):
    if len(a) == 3:
        return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
    return sum(p * q for p, q in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unit(v):
    n = math.sqrt(dot(v, v))
    return (v[0] / n, v[1] / n, v[2] / n) if len(v) == 3 else tuple(c / n for c in v)


def turned(v, axis, degrees):
    a = math.radians(degrees)
    c, s, k, d = math.cos(a), math.sin(a), cross(axis, v), dot(axis, v)
    return tuple(v[i] * c + k[i] * s + axis[i] * d * (1 - c) for i in range(3))
