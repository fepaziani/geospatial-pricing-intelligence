"""Read compact GeoSampa WFS pages without expanding all coordinates at once."""

import json


def features(path, *, count, total, order_by=None):
    text = path.read_text(encoding="utf8")
    prefix, marker, body = text.partition('"features":[')
    if not marker:
        raise ValueError(f"Invalid WFS page {path.name}")
    del text
    decode = json.JSONDecoder().raw_decode
    offsets = []
    pos = 0
    for i in range(count):
        feature, end = decode(body, pos)
        if order_by is None:
            yield feature
        else:
            offsets.append((feature["properties"][order_by], pos))
        if i + 1 < count and body[end] != ",":
            raise ValueError("Incomplete WFS feature array")
        pos = end + 1
    page = json.loads(prefix + marker + body[end:])
    if not (
        page["numberMatched"] == total
        and page["numberReturned"] == count
        and page["crs"]["properties"]["name"] == "urn:ogc:def:crs:EPSG::31983"
    ):
        raise ValueError("Incomplete or unprojected WFS layer")
    for _, offset in sorted(offsets):
        yield decode(body, offset)[0]
