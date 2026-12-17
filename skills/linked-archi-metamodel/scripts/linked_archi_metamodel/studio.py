"""la-studio: Metamodel Studio's command line (npm package @linked.archi/metamodel-studio).

The studio turns a project into the documents of a metamodel. Its `lint` is the check, `generate` writes the
ontology, the shapes, the taxonomy, the viewpoints, the notation and the manifest, `import` reads published Turtle
into a project, and `template` gives its starting points, ArchiMate 4.0 among them. The skill writes the project
and leaves the RDF to the studio, so that what the agent drafts and what the person fine-tunes in the studio's
page are one file, made into documents one way.

Resolved in this order: the command in `$LA_STUDIO` (e.g. `node /path/to/metamodel-studio/scripts/cli.js`),
`la-studio` on PATH, then `npx --yes @linked.archi/metamodel-studio@0.3`, which needs the network the first time
(set `LA_STUDIO_NPX=0` to never use it).
"""
from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

PACKAGE = "@linked.archi/metamodel-studio"
#: The minor release series this skill reads. In 0.x a minor release may change the project's format or the
#: commands; npx takes the newest patch of this series and nothing newer.
SERIES = "0.3"
NPX_PACKAGE = f"{PACKAGE}@{SERIES}"
#: The page that serves the studio without installing anything; the project stays in the visitor's browser.
HOSTED_PAGE = "https://linked-archi.github.io/metamodel-studio/"
LOCAL_PAGE = "http://127.0.0.1:8000/"


class StudioError(Exception):
    """la-studio could not be found or did not run."""


def resolve():
    """The command as a list of words, and how it was found; (None, why) when there is none."""
    env = os.environ.get("LA_STUDIO", "").strip()
    if env:
        # Commands run in other directories, where a path given relative to here would not be found.
        return [os.path.abspath(w) if os.sep in w and not os.path.isabs(w) and os.path.exists(w) else w
                for w in shlex.split(env)], "$LA_STUDIO"
    exe = shutil.which("la-studio")
    if exe:
        return [exe], "PATH"
    npx = shutil.which("npx")
    if npx and os.environ.get("LA_STUDIO_NPX", "1") != "0":
        return [npx, "--yes", NPX_PACKAGE], "npx"
    return None, (f"not found: install it with `npm install --global {NPX_PACKAGE}`, or set LA_STUDIO "
                  "(Node.js 18 or newer)")


def require():
    command, how = resolve()
    if command is None:
        raise StudioError(f"la-studio {how}")
    return command, how


def run(command, args, cwd=None, timeout=300):
    """Run la-studio; returns (exit code, stdout, stderr)."""
    try:
        done = subprocess.run(command + [str(a) for a in args], cwd=cwd, capture_output=True, text=True,
                              timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise StudioError(f"la-studio could not run: {e}") from None
    return done.returncode, done.stdout, done.stderr


def version(command):
    """The release la-studio reports, e.g. "0.3.1"; None if it does not answer."""
    try:
        code, out, _ = run(command, ["--version"], timeout=300)
    except StudioError:
        return None
    words = out.strip().split()
    return words[-1] if code == 0 and words else None


def lint(command, project_path):
    """The studio's checks of a project: (findings, stderr). A finding is a dict: level, tab, id, message."""
    code, out, err = run(command, ["lint", Path(project_path).resolve()])
    findings = []
    for line in out.splitlines():
        parts = line.split("\t", 3)
        if len(parts) != 4:
            continue
        level, tab, ident, message = parts
        findings.append({"level": level, "source": "studio", "tab": tab, "id": "" if ident == "-" else ident,
                         "message": message})
    if code not in (0, 1) or (code == 1 and not any(f["level"] == "error" for f in findings)):
        raise StudioError(f"la-studio lint failed: {(err or out).strip()[:400]}")
    return findings, err


def generate(command, project_path, outdir):
    """Write the asset set; returns (files written, the error lines the studio printed)."""
    outdir = Path(outdir).resolve()
    code, out, err = run(command, ["generate", Path(project_path).resolve(), "-o", outdir])
    files = [line.strip() for line in out.splitlines() if line.strip()]
    errors = [line[len("error: "):] if line.startswith("error: ") else line for line in err.splitlines() if line.strip()]
    if code != 0 and not errors:
        errors = [f"la-studio generate exited with {code}"]
    return files, errors


def import_turtle(command, files, out_path):
    """Turtle documents into a project file; returns the importer's report lines."""
    code, out, err = run(command, ["import", *[Path(f).resolve() for f in files], "-o", Path(out_path).resolve()])
    if code != 0:
        raise StudioError(f"la-studio import failed: {(err or out).strip()[:400]}")
    return [line for line in err.splitlines() if line.strip()]


def template(command, name):
    """A starting point the studio bundles (blank, cloudplatform, archimate4), as a project."""
    code, out, err = run(command, ["template", name])
    if code != 0:
        raise StudioError(f"la-studio template {name} failed: {(err or out).strip()[:400]}")
    return json.loads(out)


def imported_project(command, files):
    """Turtle documents read into a project, without keeping a file."""
    with tempfile.TemporaryDirectory(prefix="la-metamodel-") as tmp:
        out = Path(tmp) / "imported.studio.json"
        report = import_turtle(command, files, out)
        return json.loads(out.read_text(encoding="utf-8")), report


def serve_command(command, how):
    """What a person types to open the studio's page on their computer."""
    if how == "npx":
        return f"npx --yes {NPX_PACKAGE} serve"
    if how == "$LA_STUDIO":
        return shlex.join(command + ["serve"])
    return "la-studio serve"
