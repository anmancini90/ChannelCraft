"""Read a ChannelCraft channel into two portable, offline review snapshots.

Both entry points return text. Only the caller writes the snapshots. All links
are relative to the channel root and point to existing, ordinary local files.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from html import escape
import json
from pathlib import Path, PureWindowsPath
import re
import stat
from urllib.parse import quote


_STAGES = {
    "01-research": "Research", "02-package": "Package", "03-script": "Script",
    "04-production": "Production", "05-review": "Review", "06-handoff": "Handoff",
    "07-learn": "Learn", "complete": "Complete",
}
_VIDEO = {".mp4", ".m4v", ".mov", ".webm"}
_IMAGE = {".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif"}
# Exclude separators, URI schemes, encoded escapes, hidden files and device names.
_COMPONENT = re.compile(r"[\w][\w .()#&'@,+-]*\Z")


@dataclass(frozen=True)
class _Episode:
    title: str
    idea: str
    stage: str
    specs: str
    action: str
    updated: str
    revision: str
    record: str
    notes: dict[str, str]
    review: str
    missing: bool


def _text(value: object, fallback: str = "") -> str:
    if not isinstance(value, str):
        return fallback
    return " ".join("".join(c if c.isprintable() else " " for c in value).split()) or fallback


def _ordinary(path: Path, *, directory: bool = False, nonempty: bool = False) -> bool:
    """Do not follow symlinks, junctions or other Windows reparse points."""
    try:
        attrs = path.lstat()
    except (OSError, ValueError):
        return False
    if getattr(attrs, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        return False
    if directory:
        return stat.S_ISDIR(attrs.st_mode)
    return stat.S_ISREG(attrs.st_mode) and (not nonempty or attrs.st_size > 0)


def _component(name: str) -> bool:
    return (bool(_COMPONENT.fullmatch(name)) and not name.endswith((" ", "."))
            and not PureWindowsPath(name).is_reserved())


def _read(path: Path) -> dict:
    if _ordinary(path):
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            if isinstance(data, dict):
                return data
        except (OSError, ValueError, RecursionError):
            pass
    return {}


def _media(folder: Path, raw: object) -> str:
    if not isinstance(raw, str) or not raw or len(raw) > 4096:
        return ""
    parts = raw.replace("\\", "/").split("/")
    if not all(_component(part) for part in parts):
        return ""
    if Path(parts[-1]).suffix.lower() not in _IMAGE | _VIDEO:
        return ""
    for directory in parts[:-1]:
        folder /= directory
        if not _ordinary(folder, directory=True):
            return ""
    return quote("/".join(parts)) if _ordinary(folder / parts[-1], nonempty=True) else ""


def _specs(data: dict, defaults: dict) -> str:
    return "  /  ".join(item.capitalize() for key in ("format", "style")
                        if (item := _text(data.get(key), _text(defaults.get(key)))))


def _snapshot(channel: Path) -> tuple[dict, list[_Episode], list[str]]:
    channel = Path(channel).absolute()
    if (channel.drive.startswith("\\\\") or
            not all(_ordinary(p, directory=True) for p in [*reversed(channel.parents), channel])):
        return {}, [], ["The local channel folder is unavailable."]
    profile = _read(channel / "profile.json")
    if profile.get("channel") != channel.name:
        return {}, [], ["Check the channel identity before opening the board."]
    issues = [] if profile else ["Check the local channel profile."]
    episodes = []
    root = channel / "episodes"
    if not _ordinary(root, directory=True):
        return profile, [], issues
    try:
        folders = sorted(root.iterdir(), key=lambda p: p.name.casefold())
    except OSError:
        return profile, [], issues + ["Could not open the episodes folder."]
    for folder in folders:
        if not _component(folder.name) or not _ordinary(folder, directory=True):
            continue
        data = _read(folder / "episode.json")
        if data.get("channel") != channel.name or data.get("slug") != folder.name:
            issues.append(f"Check the episode record and stage in {folder.name}.")
            continue
        stage = _text(data.get("stage"))
        if stage not in _STAGES:
            issues.append(f"Check the episode record and stage in {folder.name}.")
            continue
        prefix = "episodes/" + quote(folder.name) + "/"
        notes = {key: prefix + key + ".md" for key in _STAGES
                 if _ordinary(folder / (key + ".md"))}
        raw = data.get("review")
        media = _media(folder, raw)
        rev = data.get("revision")
        fallback = f"Open the {_STAGES[stage].lower()} notes." if stage in notes else "Check the episode record."
        episodes.append(_Episode(
            _text(data.get("title"), folder.name), _text(data.get("idea")), stage,
            _specs(data, profile), _text(data.get("next_action"), fallback) if stage != "complete" else "",
            _text(data.get("updated")), f"Revision {rev}" if type(rev) is int and rev >= 0 else "",
            prefix + "episode.json", notes, prefix + media if media else "", bool(raw and not media),
        ))
    # Stable sort puts the newest ISO timestamps first within each decision group.
    episodes.sort(key=lambda e: e.updated, reverse=True)
    episodes.sort(key=lambda e: (e.stage == "complete", e.stage != "05-review", not e.review))
    return profile, episodes, issues


def _details(e: _Episode) -> str:
    try:
        updated = datetime.fromisoformat(e.updated.replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        updated = ""
    return "  ·  ".join(x for x in (e.specs, e.revision, updated) if x)


def _profile(profile: dict) -> tuple[str, str, str, str]:
    shown = profile.copy()
    pending = profile.get("provisional")
    if isinstance(pending, dict):
        for key in ("style", "format"):
            if key in pending:
                shown[key] = key + " open"
    return (_text(profile.get("name"), "Your channel"), _text(profile.get("promise")),
            _text(profile.get("audience")), _specs(shown, {}))


def _hq(channel: Path, profile: dict) -> list[tuple[str, str]]:
    if not isinstance(profile.get("setup"), dict):
        return []
    return [(label, file) for label, file in (("Channel HQ", "HQ.md"), ("Pilot ideas", "pitches.md"),
                                              ("Shared decisions", "shared.md"), ("Operations", "operations.md"))
            if _ordinary(channel / file)]


def _stage(key: str) -> str:
    return f"{key[:2]} {_STAGES[key]}" if key != "complete" else "Complete"


def _empty(has_completed: bool, issues: list[str]) -> str:
    if issues:
        return "Check the files listed below before choosing the next episode."
    if has_completed:
        return "All episodes are complete. Use the latest results to choose the next idea."
    return "Start with one episode idea. Name the question your viewer wants answered."


def _md(text: str) -> str:
    """Quote user text as plain prose, including wiki, tag and autolink syntax."""
    # Keep prose readable in source view. Only escape punctuation that can
    # introduce markup, a list, an autolink or a frontmatter delimiter.
    return re.sub(r"^-|^\d+[.)](?= |$)|\.(?=\w)|[^\w ,.;’'“”?!–—·/()-]|_",
                  lambda m: m[0][:-1] + f"&#{ord(m[0][-1])};", text)


def markdown(channel: Path) -> str:
    """A readable Obsidian index with folder-relative Markdown links."""
    profile, episodes, issues = _snapshot(channel)
    name, promise, audience, specs = _profile(profile)
    lines = [f"# {_md(name)}", ""]
    if promise:
        lines.extend([_md(promise), ""])
    if audience:
        lines.extend(["**Audience**  " + _md(audience), ""])
    if specs:
        lines.extend([_md(specs), ""])
    hq = _hq(channel, profile)
    if hq:
        lines.extend([" · ".join(f"[{label}]({file})" for label, file in hq), ""])
    groups = (("Up next", [e for e in episodes if e.stage != "complete"]),
              ("Completed", [e for e in episodes if e.stage == "complete"]))
    for title, group in groups:
        if title == "Completed" and not group:
            continue
        lines.extend(["## " + title, ""])
        if not group:
            lines.extend(["Choose a pilot with your agent." if hq and not episodes and not issues
                          else _empty(bool(episodes), issues), ""])
        for e in group:
            lines.extend([f"### {_md(e.title)}", "", f"**{_stage(e.stage)}**  {_md(_details(e))}".rstrip(), ""])
            if e.action:
                lines.extend(["> [!todo] Next action", "> " + _md(e.action), ""])
            if e.review:
                lines.extend([f"[Open review]({e.review})", ""])
            elif e.missing:
                lines.extend(["Review unavailable. Check the local file.", ""])
            if e.idea and e.idea != e.title:
                lines.extend([_md(e.idea), ""])
            links = [f"[{_stage(k)}]({url})" for k, url in e.notes.items()]
            links.append(f"[Episode record]({e.record})")
            lines.extend([" · ".join(links), ""])
    if issues:
        lines.extend(["## Check files", ""])
        lines.extend("- " + _md(issue) for issue in issues)
    return "\n".join(lines).rstrip() + "\n"


_CSS = """
:root{--ink:#192d2c;--muted:#50625e;--teal:#075950;--paper:#f7f4eb;--line:#cbcfc2;--orange:#fc753c}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);
font:1rem/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;overflow-wrap:anywhere}
main{max-width:1180px;margin:auto;padding:0 clamp(1.2rem,5vw,4rem) 2.5rem}
header,footer,.links,figcaption,.identity{display:flex;align-items:center;flex-wrap:wrap;gap:.55rem 1rem}
header,footer,figcaption{justify-content:space-between}header{padding:1.35rem 0;border-bottom:1px solid var(--ink)}
.identity{font-size:1.15rem;font-weight:750;letter-spacing:-.04em;gap:.65rem}
.mark{display:grid;place-items:center;width:1.8rem;height:1.35rem;border-radius:4px;background:var(--teal);
box-shadow:-3px -3px 0 var(--paper),-5px -5px 0 var(--orange);margin:5px 0 0 5px}
.mark:after{content:"";border:5px solid transparent;border-left:8px solid white;margin-right:-6px}
h1,h2,h3,p,figure{margin:0}h1,h2,h3{line-height:1.08;letter-spacing:-.04em;text-wrap:balance}
h1{font-size:clamp(2.15rem,5vw,4.4rem)}.mast{padding:clamp(1.6rem,4vw,3.4rem) 0 1.6rem}
.mast p{margin-top:.6rem;max-width:68ch}.meta,footer,figcaption{font-size:.9rem;color:var(--muted)}
.label{color:var(--teal);font-weight:750;font-size:.76rem;letter-spacing:.1em;text-transform:uppercase}
.focus{padding:clamp(1.25rem,3.3vw,2.6rem);border-top:4px solid var(--orange);background:#fffdf7}
.media{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,.86fr);align-items:center;gap:2rem}
.focus h2{font-size:clamp(1.75rem,3.6vw,3rem);max-width:26ch;margin-top:.7rem}
.meta,.idea{margin-top:.6rem}.idea{max-width:66ch}.action{margin:1.3rem 0 .9rem}
.action p{font-size:1.14rem;line-height:1.4;font-weight:600;margin-top:.3rem;max-width:48ch}
a{color:var(--teal);text-decoration-thickness:1px;text-underline-offset:.22em}
a:hover{text-decoration-thickness:2px}a:focus-visible{outline:3px solid #a53d10;outline-offset:4px}
.links{margin-top:.85rem;font-weight:600;font-size:.93rem;gap:.2rem .95rem}
.links a,figcaption a{display:inline-flex;align-items:center;min-height:44px}
.primary{padding:.5rem .95rem;background:var(--teal);color:white;border-radius:5px;text-decoration:none}
.primary:hover{background:#003d38}figure{min-width:0}
video,img{display:block;max-width:100%;width:100%;max-height:62vh;object-fit:contain;
background:#142322;border-radius:5px}img{width:auto;margin:auto}figcaption{margin-top:.35rem}
.group{font-size:1.6rem;margin:2.3rem 0 .8rem}.entry{border-top:1px solid var(--line);padding:1.4rem 0}
h3{font-size:1.42rem;margin-top:.4rem}.entry .action{margin:.6rem 0 0}.entry .action p{font-size:1rem}
.notice{color:#903612;margin-top:.55rem}footer{border-top:1px solid var(--ink);margin-top:2rem;padding-top:1rem}
@media(max-width:760px){.media{display:flex;flex-direction:column;align-items:stretch;gap:.8rem}
.focus{margin:0 -1.2rem}.action{margin:1rem 0 .6rem}.links{gap:.2rem .8rem}.mast{padding-top:1.4rem}}
@media print{body,.focus{background:white}.entry,figure{break-inside:avoid}.primary{color:var(--ink)}}
"""


def _preview(e: _Episode) -> str:
    if e.review:
        label = escape("Review of " + e.title)
        link = f'<a href="{e.review}">Open full size</a>'
        if Path(e.review).suffix.lower() in _VIDEO:
            player = (f'<video src="{e.review}" aria-label="{label}" controls playsinline '
                      f'preload="metadata">Open the video below.</video>')
        else:
            player = f'<img src="{e.review}" alt="{label}">'
        return f'<figure>{player}<figcaption>Local review {link}</figcaption></figure>'
    return ""


def _episode(e: _Episode, featured: bool) -> str:
    heading = "h2" if featured else "h3"
    layout = "focus" if featured else "entry"
    if featured and e.review:
        layout += " media"
    status = "Up next &nbsp; / &nbsp; " if featured else ""
    html = [f'<article class="{layout}"><div>',
            f'<div class="label">{status}{_stage(e.stage)}</div>',
            f'<{heading}>{escape(e.title)}</{heading}>']
    if _details(e):
        html.append(f'<p class="meta">{escape(_details(e))}</p>')
    if e.action:
        html.append(f'<div class="action"><div class="label">Next action</div><p>{escape(e.action)}</p></div>')
    if e.missing:
        html.append('<p class="notice">Review unavailable. Check the local file.</p>')
    if e.idea and e.idea != e.title:
        html.append(f'<p class="idea">{escape(e.idea)}</p>')
    html.append('<div class="links">')
    if e.review and not featured:
        html.append(f'<a class="primary" href="{e.review}">Open review</a>')
    if e.stage in e.notes:
        html.append(f'<a class="primary" href="{e.notes[e.stage]}">Open {_STAGES[e.stage].lower()} notes</a>')
    html.extend(f'<a href="{url}">{_stage(k)}</a>' for k, url in e.notes.items() if k != e.stage)
    html.append(f'<a href="{e.record}">Episode record</a></div></div>')
    if featured:
        html.append(_preview(e))
    html.append("</article>")
    return "\n".join(html)


def render(channel: Path) -> str:
    """Generate a self-contained HTML board with native image and video review."""
    profile, episodes, issues = _snapshot(channel)
    name, promise, audience, specs = _profile(profile)
    active = [e for e in episodes if e.stage != "complete"]
    finished = [e for e in episodes if e.stage == "complete"]
    waiting = sum(e.stage == "05-review" for e in active)
    html = [f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src 'self' file:; media-src 'self' file:; base-uri 'none'; form-action 'none'">
<title>{escape(name)} · ChannelCraft</title><style>{_CSS}</style></head>
<body><main><header><div class="identity"><span class="mark" aria-hidden="true"></span>ChannelCraft</div>
<div class="label">Local review</div></header>
<div class="mast"><h1>{escape(name)}</h1>"""]
    if promise:
        html.append(f'<p>{escape(promise)}</p>')
    if audience or specs:
        byline = "  ·  ".join(s for s in (f"For {audience}" if audience else "", specs) if s)
        html.append(f'<p class="meta">{escape(byline)}</p>')
    hq = _hq(channel, profile)
    if hq:
        html.append('<nav class="links" aria-label="Channel">' +
                    "".join(f'<a href="{file}">{label}</a>' for label, file in hq) + '</nav>')
    html.append("</div>")
    if active:
        html.append(_episode(active[0], True))
    elif hq and not finished and not issues:
        html.append('<section class="focus"><div class="label">Up next</div><h2>Choose your first video</h2>'
                    '<p class="idea">Review the ideas in your channel chat. Pick one to start production.</p></section>')
    else:
        html.append(f'<section class="focus"><h2>Up next</h2><p class="idea">{_empty(bool(finished), issues)}</p></section>')
    for title, group in (("Also in progress", active[1:]), ("Completed", finished)):
        if group:
            html.append(f'<h2 class="group">{title}</h2>')
            html.extend(_episode(e, False) for e in group)
    if issues:
        html.append('<h2 class="group">Check files</h2>')
        html.extend(f'<p class="notice">{escape(msg)}</p>' for msg in issues)
    html.append(f"""<footer><span>{len(active)} active · {waiting} in review · {len(finished)} complete</span>
<span>Offline snapshot</span></footer></main></body></html>""")
    return "\n".join(html) + "\n"
