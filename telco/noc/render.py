"""The whole world as plain text, for an arm that has no tools."""

from __future__ import annotations

from telco.noc.world import World


def alarm_line(a) -> str:
    state = "active" if not a.cleared_at else f"cleared {a.cleared_at[11:19]}"
    flags = (f" [maint {a.maint}]" if a.maint else "") + (f" [note: {a.note}]" if a.note else "")
    return f"{a.id} {a.raised_at} {a.severity} {a.kind} {a.element} {state}{flags} | {a.text}"


def change_line(c) -> str:
    comment = f" comment: {c.comment}" if c.comment else ""
    return (
        f"{c.id} {c.start} to {c.end} target={c.target} status={c.status} owner={c.owner} "
        f"rollback={c.rollback_id} | {c.summary}{comment}"
    )


def element_line(e) -> str:
    extras = " ".join(f"{k}={v}" for k, v in sorted(e.attrs.items()))
    deps = ",".join(e.depends_on) or "-"
    ends = f" ends={'<->'.join(e.ends)}" if e.ends else ""
    return f"{e.id} {e.kind} region={e.region} depends_on={deps}{ends} {extras}".rstrip()


def render_world(world: World) -> str:
    out = ["== ELEMENTS =="] + [element_line(e) for e in world.elements.values()]
    out += ["== CHANGE LOG =="] + [change_line(c) for c in world.changes]
    out.append("== MAINTENANCE CALENDAR ==")
    out += [
        f"{w.id} {w.start} to {w.end} scope={','.join(w.scope)} | {w.description}"
        for w in world.windows
    ]
    out += ["== RUNBOOKS =="] + [r.text() + "\n" for r in world.runbooks]
    out += ["== ALARMS (receipt order) =="] + [alarm_line(a) for a in world.alarms]
    return "\n".join(out)
