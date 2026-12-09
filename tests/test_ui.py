"""The interface's stylesheet: a class name belongs to one component.

12-07: the Tracekit proof card (12-06) took the class name the provider cards already had, `.pcard`, and its later rule
(`display: flex`) won over theirs (`display: grid`): every provider card was squeezed into one row, its text in narrow
columns, for a day before anyone saw it. A selector may start more than one top-level rule to add properties, never
to set one it already set to something else.
"""
import pathlib
import re
import unittest

CSS = pathlib.Path(__file__).resolve().parents[1] / "autolab" / "ui" / "styles.css"


def conflicts(css):
    """[(selector, property, first value, later value)] where top-level rules (outside @media and the like) of the
    same selector set the same property to different values."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    seen, out, depth = {}, [], 0
    for m in re.finditer(r"([^{}]*)\{([^{}]*)\}|([^{}]*\{)|(\})", css):
        if m.group(3) is not None:   # an at-rule's block opens
            depth += 1
            continue
        if m.group(4) is not None:
            depth = max(0, depth - 1)
            continue
        if depth:
            continue
        props = dict((k.strip(), v.strip()) for k, _, v in (d.partition(":") for d in m.group(2).split(";")) if v)
        for sel in (" ".join(s.split()) for s in m.group(1).split(",")):
            mine = seen.setdefault(sel, {})
            for k, v in props.items():
                if k in mine and mine[k] != v:
                    out.append((sel, k, mine[k], v))
                mine.setdefault(k, v)
    return out


class StylesheetTests(unittest.TestCase):
    def test_no_class_is_two_components(self):
        self.assertEqual(conflicts(CSS.read_text(encoding="utf-8")), [])

    def test_the_check_sees_a_class_two_components_share(self):
        self.assertEqual(conflicts(".pcard { display: grid; gap: 9px; }\n.menu { x: 1 }\n.pcard { display: flex; }"),
                         [(".pcard", "display", "grid", "flex")])
        self.assertEqual(conflicts(".a { x: 1 }\n.a { y: 2 }\n@media (max-width: 9px) { .a { x: 3 } }"), [])


if __name__ == "__main__":
    unittest.main()
