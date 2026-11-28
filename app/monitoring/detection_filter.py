from dataclasses import dataclass


@dataclass(frozen=True)
class Detection:
    kind: str
    confidence: float
    bounds: tuple[float, float, float, float]


def restore_bounds(box, left, top, scale_x, scale_y, width, height):
    x1, y1, x2, y2 = box
    bounds = (
        max(0, (x1 - left) / scale_x),
        max(0, (y1 - top) / scale_y),
        min(width, (x2 - left) / scale_x),
        min(height, (y2 - top) / scale_y),
    )
    return bounds if bounds[0] < bounds[2] and bounds[1] < bounds[3] else None


def overlaps(a, b, threshold):
    ax, ay, ar, ab = a
    bx, by, br, bb = b
    intersection = (
        max(0, min(ar, br) - max(ax, bx)) * max(0, min(ab, bb) - max(ay, by))
    )
    union = (ar - ax) * (ab - ay) + (br - bx) * (bb - by) - intersection
    if union > 0 and intersection / union > threshold:
        return True

    acx, acy = (ax + ar) / 2, (ay + ab) / 2
    bcx, bcy = (bx + br) / 2, (by + bb) / 2
    return (
        (bx <= acx <= br and by <= acy <= bb)
        or (ax <= bcx <= ar and ay <= bcy <= ab)
    )


def suppress_overlaps(detections, threshold):
    selected = []
    by_class = {}
    for candidate in sorted(detections, key=lambda item: item.confidence, reverse=True):
        previous = by_class.setdefault(candidate.kind, [])
        if any(overlaps(candidate.bounds, item.bounds, threshold) for item in previous):
            continue
        previous.append(candidate)
        selected.append(candidate)
    return selected


def invalid_phone_region(bounds, width, height):
    x1, y1, x2, y2 = bounds
    width_fraction = (x2 - x1) / width
    height_fraction = (y2 - y1) / height
    beside_edge = x1 <= width * 0.025 or x2 >= width * 0.975
    return width_fraction * height_fraction > 0.60 or (
        beside_edge and height_fraction > 0.70
    )