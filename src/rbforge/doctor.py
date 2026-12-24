"""Doctor: every question answered independently, each with its fix."""
import os

from . import (agents, capabilities, contract, docs as docs_mod, studio as studio_mod, tooling,
               types as types_mod)


def _line(label, value, fix=None):
    width = max(0, 30 - len(label))
    out = "%s %s %s" % (label, "." * width, value)
    if fix:
        out += "\n%s-> fix: %s" % (" " * 34, fix)
    return out


def collect(probe=True, host_vision=None):
    """Everything doctor knows. Machine-readable form.

    Three causes, kept apart because they fail for different reasons: the forge's own payload
    (`payload`), Studio and its MCP (`studio`, `mcp_probe`), and the optional toolchain (`toolchain`).
    `failures` lists only what stops the forge itself from working; an absent Studio or tool is a
    reported state with its fix, not a failure of this install.
    """
    from concurrent.futures import ThreadPoolExecutor

    # Each of these waits on other processes (tasklist, the MCP handshake, eight `--version` runs),
    # so they wait side by side: the report takes as long as the slowest, not the sum.
    from . import skills

    with ThreadPoolExecutor(max_workers=4) as pool:
        snap_job = pool.submit(studio_mod.snapshot, probe=probe)
        tools_job = pool.submit(tooling.status)
        agents_job = pool.submit(agents.status)
        skills_job = pool.submit(skills.drift)
        snap, toolchain, agent_state = snap_job.result(), tools_job.result(), agents_job.result()
        skill_state = skills_job.result()
    caps = capabilities.compute(studio_snapshot=snap, probe=False,
                                host_vision=host_vision, toolchain=toolchain)
    own = payload()
    # `doctor --json` stays under 8 KB however many tools Studio's MCP offers and however deep the
    # tool paths are: the live tool list (twice, ~750 bytes each with 44 tools), the docs freshness
    # (also under `docs`) and the tool paths (also under `toolchain`) are left to `rbforge
    # capabilities`, which prints the full matrix, and what a tool that is here is for to `rbforge
    # tools`. Counts, versions and statuses stay.
    probe_state = dict(snap.get("mcp_probe") or {})
    probe_state.pop("tools", None)
    caps_brief = {}
    for name, entry in caps.items():
        entry = dict(entry)
        if name == "official_studio_mcp":
            entry.pop("tools", None)
        entry.pop("freshness", None)
        if (toolchain.get(name) or {}).get("found"):
            entry["note"] = toolchain[name].get("version") or "version unknown"
        caps_brief[name] = entry
    return {
        "version": _version(),
        "payload": own,
        "studio": {k: v for k, v in snap.items() if k != "mcp_probe"},
        "mcp_probe": probe_state,
        # Read from the launcher's own cache, so it holds with --no-probe and beside a working agent.
        "studio_tools": contract.status(),
        "capabilities": caps_brief,
        "capabilities_by_status": capabilities.summarize(caps),
        "docs": docs_mod.freshness(),
        "toolchain": {name: {k: v for k, v in tool.items() if k != "purpose" or not tool.get("found")}
                      for name, tool in toolchain.items()},
        "types": types_mod.readiness(os.getcwd(), (toolchain.get("luau-lsp") or {}).get("found")),
        # Per agent: `configured` is the forge's own server, `studio_mcp` is Roblox's (Studio's tools).
        "agents": agent_state,
        "studio_mcp_fix": (studio_mod.QUICK_CONNECT if any(a.get("studio_mcp") is False for a in
                                                          agent_state.values()) else None),
        # Installed skill copies compared with this checkout by content hash. Drift is this PC's
        # state with its fix, never a failure of the forge itself.
        "skills": skill_state,
        "failures": [{"check": "payload", "file": rel, "cause": "missing from this install",
                      "fix": "restore the checkout (git checkout -- . or unpack the release again)"}
                     for rel in own["missing"]],
    }


def payload():
    """The forge's own files: is this install whole? Reads the checkout only, never Studio."""
    from . import paths, skills
    wanted = ["mcp_server/server.py", "rokit.toml", "templates/probes", "templates/kits",
              "templates/starter", "templates/source-controlled", "templates/studio", "templates/genre"]
    wanted += ["skills/%s/SKILL.md" % name for name in skills.OUR_SKILLS]
    missing = [rel for rel in wanted if not os.path.exists(os.path.join(paths.REPO_ROOT, *rel.split("/")))]
    from . import msix
    home = paths.home()
    return {"ok": not missing, "root": paths.REPO_ROOT, "checked": len(wanted), "missing": missing,
            # A packaged desktop app's private copy of the state folder: this process reads and writes
            # the copy, every other terminal the real one.
            "state_dir": home, "state_dir_shadowed_by": msix.shadow_of(home)}


def _version():
    from . import __version__
    return __version__


def render(report):
    """Human-readable doctor output. Optional absences are calm, failures loud."""
    s = report["studio"]
    lines = ["RobloxForge v%s doctor" % report["version"], ""]
    own = report.get("payload")
    if own:
        lines.append(_line("RobloxForge files", "complete (%d checked)" % own["checked"] if own["ok"] else
                           "INCOMPLETE: missing %s" % ", ".join(own["missing"][:5]),
                           None if own["ok"] else "restore the checkout: %s" % own["root"]))
        copy = own.get("state_dir_shadowed_by")
        if copy:
            lines.append(_line("State folder", "SPLIT: a packaged app keeps its own copy",
                               "close that app, move the contents of %s into %s, delete the copy"
                               % (copy, own["state_dir"])))
    lines.append(_line("Roblox Studio",
                       "installed (%s)" % s["studio_version"] if s["studio_installed"] else "NOT FOUND",
                       "install from roblox.com/create" if not s["studio_installed"] else None))
    running = (s["studio_process"] or {}).get("running")
    lines.append(_line("Studio running", {True: "yes", False: "no", None: "?"}[running]))
    enabled = (s["mcp_enabled_setting"] or {}).get("enabled")
    en_txt = {True: "on", False: "OFF (manual step)", None: "unknown"}[enabled]
    lines.append(_line("Studio MCP setting", en_txt,
                       studio_mod.MANUAL_ENABLE_STEPS if enabled is False else None))
    lines.append(_line("Official MCP launcher",
                       "found" if s["mcp_launcher_found"] else "not found"))
    # A mistyped RBFORGE_STUDIO or RBFORGE_MCP_LAUNCHER: say so instead of quietly reporting "not found".
    for key, label in (("studio_error", "Studio override"), ("mcp_launcher_error", "MCP launcher override")):
        bad = s.get(key)
        if bad:
            lines.append(_line(label, "INVALID: %s" % bad.get("message"), bad.get("hint")))

    p = report["mcp_probe"] or {}
    if p.get("responding") is None:
        held = s.get("detached_job")
        lines.append(_line("Studio MCP handshake",
                           "not probed (detached run %s holds the Studio connection)" % held if held else
                           "not probed (--no-probe)", "rbforge runs --job %s --wait" % held if held else None))
    elif p.get("responding"):
        lines.append(_line("Studio MCP handshake", "responding (%d tools)" % p["tool_count"]))
        places = s.get("active_places") or []
        sessions = s.get("studio_sessions") or []
        # str() because a Studio with an unsaved place can report no name at all;
        # that used to raise inside join() and take the whole report down.
        shown = "; ".join(studio_mod.describe_session(x) for x in sessions) if sessions else             ", ".join(str(p) for p in places if p)
        lines.append(_line("Active place(s)", shown if places else
                           "(none - open a place to build)",
                           "open a place in Studio" if not places else None))
        if s.get("multiple_studio_sessions"):
            lines.append(_line("Multiple sessions", "yes - address by studio_id"))
    else:
        err = p.get("error") or {}
        lines.append(_line("Studio MCP handshake", "FAILED: %s" % (err.get("message") or "timeout"),
                           studio_mod.handshake_fix(s.get("mcp_enabled_setting"))))

    calls = report.get("studio_tools") or {}
    if calls.get("status") == "drift":
        lines.append(_line("Studio tool calls", "CHANGED BY A STUDIO UPDATE: %s" % "; ".join(calls["drift"]),
                           calls.get("fix")))
    elif calls.get("status") == "ok":
        lines.append(_line("Studio tool calls", "match the installed Studio (%d tools)" % calls["tools"]))
    else:
        lines.append(_line("Studio tool calls", "not checked: %s" % calls.get("note")))

    d = report["docs"]
    if d["present"]:
        age = "%.1fh old" % d["age_hours"] if d["age_hours"] is not None else "?"
        stale = "STALE - run rbforge docs update" if d["stale"] else ""
        lines.append(_line("Creator docs cache", "%d docs, %s %s" %
                           (d["indexed_documents"] or 0, age, stale)))
    else:
        lines.append(_line("Creator docs cache", "absent", "run: rbforge docs update"))

    for name, info in report["toolchain"].items():
        lines.append(_line(name, info["path"] if info["found"] else
                           "optional / absent"))

    kinds = report.get("types") or {}
    if kinds:
        lines.append(_line("Roblox type definitions", "ready (%s)" % kinds["source"] if kinds["ready"] else
                           kinds["note"], kinds.get("fix")))

    for name, info in report["agents"].items():
        conf = info.get("configured")
        note = info.get("note")
        val = {True: "configured", False: "not configured"}.get(conf, "?")
        if conf is False and info.get("reachable_via"):
            val = "reachable via %s" % info["reachable_via"]
        if info.get("installed") is False:
            val += " (agent not installed)"
        lines.append(_line("%s integration" % name, "forge MCP server %s" % val if conf is not None else val,
                           note))

    wired = []
    for name, info in report["agents"].items():
        if "studio_mcp" in info:
            word = {True: "registered", False: "not registered"}.get(info["studio_mcp"], "unknown")
            wired.append("%s %s" % (name, info.get("studio_mcp_note") or word))
    if wired:
        lines.append(_line("Studio's own MCP in agents", ", ".join(wired), report.get("studio_mcp_fix")))

    for name, info in (report.get("skills") or {}).items():
        if info.get("note"):
            lines.append(_line("%s skills" % name, "no skill folder"))
            continue
        val = "current" if info.get("current") else "%s (%d to fix)" % (info.get("state"), info.get("problems", 0))
        lines.append(_line("%s skills" % name, val, info.get("fix")))

    lines.append("")
    lines.append("Capabilities: " + ", ".join(
        "%s=%d" % (k, len(v)) for k, v in
        sorted(report["capabilities_by_status"].items())))
    return "\n".join(lines)
