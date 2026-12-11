"""Write tiny .osm files for loader tests."""
from pathlib import Path

# 0.001° of latitude ≈ 111 m; of longitude at 42.7° ≈ 81.7 m
LAT0, LON0 = 42.70, 23.30


def write_osm(path: Path, nodes: dict, ways: list) -> Path:
    """nodes: {id: (x_m, y_m, {tags})}; ways: [(id, [node ids], {tags})]."""
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<osm version="0.6">']
    for nid, (x, y, tags) in nodes.items():
        lat = LAT0 + y / 111_132.0
        lon = LON0 + x / 81_786.0
        out.append(f'<node id="{nid}" version="1" lat="{lat:.9f}" lon="{lon:.9f}">')
        out += [f'<tag k="{k}" v="{v}"/>' for k, v in tags.items()]
        out.append("</node>")
    for wid, refs, tags in ways:
        out.append(f'<way id="{wid}" version="1">')
        out += [f'<nd ref="{r}"/>' for r in refs]
        out += [f'<tag k="{k}" v="{v}"/>' for k, v in tags.items()]
        out.append("</way>")
    out.append("</osm>")
    path.write_text("\n".join(out), encoding="utf-8")
    return path
