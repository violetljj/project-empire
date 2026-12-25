"""Two real leaves on free-hanging cloth; extract discards SOLIDIFY linings."""


def line(f, rows, m, front):
    # 'front' is the nominal exterior for row-major winding, not camera direction.
    # Split the surfaces (not joined): simplifier budgets each physical side separately.
    for s in (1, -1):
        f.panel([[p + front * (s * 0.00155) for p in row] for row in rows], m, False, s < 0)


def audit(tag, stage, role, raw, target=None):
    import json

    import numpy as np
    from strip import meshes

    # Project only the broad cloth (material zero), not piping or clasps.
    # Missing one side is otherwise masked by the cylindrical knitted hem.
    specs = {
        "Crucible": ("Chest | Charter", 1),
        "Spindle": ("Q · Tassel", 1),
        "Cleaver": ("Q · Tassel", 1),
        "Gable": ("Lance • shaft Pennon", 0),
        "Skald": ("Q · Cloak", 1),
        "Gull": ("Sword • swallowtail", None),
        "Salve": ("Sword • swallowtail", None),
    }
    if tag not in specs:
        return {}
    prefix, axis = specs[tag]
    names = json.loads((stage / (role + "Source.json")).read_bytes())
    source = next(i for i, (n, *_) in enumerate(names) if n.startswith(prefix))
    with np.load(stage / (role + ".npz")) as m:
        p = m["p"].astype(float)
        sheet = (m["obj"] == source) & (m["mat"] == 0)
    if axis is None:
        _, _, vt = np.linalg.svd(p[sheet] - p[sheet].mean(0), full_matrices=False)
        direction = vt[-1]
    else:
        direction = np.eye(3)[axis]
    # Compare against the fitted master, not pattern dimensions. The militia
    # shortens pennons in Z after mounting on the shaft.
    with np.load(stage / (role + "Source.npz")) as master:
        q, t, m = [master[k + str(source)] for k in "ptm"]
        a, b, c = q[t[m == 0]].transpose(1, 0, 2)
        sides = np.cross(b - a, c - a) @ direction * 0.5
        nominal = max(float(np.maximum(s * sides, 0).sum()) for s in [-1, 1])
        assert nominal > 0.007
    report = []
    for t in meshes(raw):
        a, b, c = p[t[sheet[t[:, 0]]]].transpose(1, 0, 2)
        sides = np.cross(b - a, c - a) @ direction * 0.5
        report.append([round(float(np.maximum(s * sides, 0).sum()), 5) for s in [-1, 1]])
    print("SILK", tag, report, flush=True)
    assert min(min(r) for r in report) >= 0.82 * nominal, report
    result = {"clothFrontBackSquareMetres": report, "masterSingleSideSquareMetres": round(nominal, 6)}
    mark = None
    if tag in ("Gull", "Salve"):
        # The medical cross must survive even when its fabric base does.
        from medic import panels as select_panels

        mark = select_panels(tag, stage)
        panels = []
        for t in meshes(raw):
            a, b, c = p[t[mark[t[:, 0]]]].transpose(1, 0, 2)
            projected = np.cross(b - a, c - a) @ direction * 0.5
            panels.append([round(float(np.maximum(s * projected, 0).sum()), 5) for s in [-1, 1]])
        result["crossProjectedSquareMetres"] = panels
        print("INK", tag, panels, flush=True)
        assert min(min(r) for r in panels) > 0.013, panels
    if target:
        from fabric_views import sheet as pair

        result.update(pair(stage, tag, role, raw, target[0], sheet, target[1], mark))
    return result
