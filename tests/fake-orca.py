#!/usr/bin/env python3
# Stands in for the orca CLI: records calls, and plays each worker's step through the real harness hooks.
import json, os, re, subprocess, sys
state_path = os.environ["FAKE_ORCA_STATE"]
state = json.load(open(state_path)) if os.path.exists(state_path) else {"n": 0, "queue": [], "held": {}, "calls": [], "judged": 0}
args = [a for a in sys.argv[1:] if a != "--json"]
state["calls"].append(args[:2])
opt = lambda k: args[args.index(k) + 1] if k in args else None
agent = None   # the agent CLI of the worker being played
def harness(cwd, *a, stdin=""):
    if a[:1] == ("hook",) and agent and os.environ.get("FAKE_ORCA_FROM"):
        a = ("hook", "--from", agent) + a[1:]
    return subprocess.run(["python3", os.path.join(cwd, "scripts/harness/lib/harness.py")] + list(a), cwd=cwd, input=stdin, capture_output=True, text=True)
def done(d, h, body="ok", outcome="succeeded"):
    state["queue"].append({"id": "m%d" % len(state["calls"]), "type": "worker_done", "from_handle": h, "body": body, "payload": json.dumps({"dispatchId": d, "outcome": outcome})})
def report(agent, body):
    return json.dumps({"agent_type": agent, "last_assistant_message": "```json\n" + json.dumps(body) + "\n```"})
result = {}
if args[:2] == ["orchestration", "run-create"]:
    result = {"run": {"id": "run_test"}}
elif args[:2] == ["orchestration", "worker-start"]:
    state["n"] += 1
    d, h = "dispatch_%d" % state["n"], "term_%d" % state["n"]
    sel = opt("--worktree")
    cwd = next(w["path"] for w in state["worktrees"] if "id:" + w["id"] == sel) if sel.startswith("id:") else sel[len("path:"):]
    spec = opt("--spec")
    state.setdefault("specs", []).append(spec)
    state.setdefault("agents", []).append(opt("--agent") or opt("--terminal"))
    launched = re.match(r"term_launched_(\d+)$", opt("--terminal") or "")
    agent = opt("--agent") or (state["terminals"][int(launched.group(1)) - 1].split()[0] if launched else None)
    m = re.match(r"Harness step for task (\S+) \(\"[^\"]*\"\): (\w+)\.", spec)
    # FAKE_ORCA_FAIL: JSON rules {"step", "agent"?, "via": "status"|"done"|"terminal", "text", "once"?, "play"?}.
    rule = None
    for i, r in enumerate(json.loads(os.environ.get("FAKE_ORCA_FAIL") or "[]") if m else []):
        if r["step"] == m.group(2) and r.get("agent") in (None, agent) and not (r.get("once") and i in state.get("failed_rules", [])):
            state.setdefault("failed_rules", []).append(i)
            rule = r
            break
    if rule and not rule.get("play"):
        via = rule.get("via", "status")
        if via == "done":
            done(d, h, rule["text"], "failed")
        else:
            state.setdefault("failures", {})[d] = rule["text"] if via == "status" else None
        if via == "terminal":
            state.setdefault("tails", {})[h] = ["$ agent", "", rule["text"]]
        m = None
    if spec.startswith("Harness question"):
        done(d, h, "ANSWER: recorded as A1 in the spec")
    elif m:
        task, step = m.groups()
        if step == "implement":
            os.makedirs(os.path.join(cwd, "src"), exist_ok=True); os.makedirs(os.path.join(cwd, "tests"), exist_ok=True)
            open(os.path.join(cwd, "src/feature_%s.py" % task.replace(".", "_")), "w").write("def f():  # AC-%s-1 AC-%s-2\n    return 1\n" % (task, task))
            open(os.path.join(cwd, "tests/test_feature_%s.py" % task.replace(".", "_")), "w").write("def test_f():  # AC-%s-1 AC-%s-2\n    assert True\n" % (task, task))
            state["queue"].append({"id": "q1", "type": "question", "from_handle": h, "body": "Which module holds f?", "payload": "{}"})
            state["held"][h] = d
        elif step == "judge":
            state["judged"] += 1
            verdict = "fail" if state["judged"] == 1 and not os.environ.get("FAKE_ORCA_JUDGE_PASSES") else "pass"
            crit = [{"id": "AC-%s-%d" % (task, n), "met": verdict == "pass", "evidence": "src/feature.py:1", "tests": ["test_f"]} for n in (1, 2)]
            findings = [{"severity": "major", "issue": os.environ["FAKE_ORCA_FINDING"]}] if verdict == "fail" and os.environ.get("FAKE_ORCA_FINDING") else []
            subprocess.run(["git", "add", "-A", "--", "src", "tests"], cwd=cwd, capture_output=True)
            harness(cwd, "hook", "judge-stop", stdin=report("judge", {"verdict": verdict, "task": task, "criteria": crit, "findings": findings, "tests": {"command": "true", "result": "passed"}, "summary": "s"}))
            done(d, h)
        elif step == "diagnose":
            harness(cwd, "hook", "debug-stop", stdin=report("debugger", {"task": task, "root_causes": [{"criterion": "AC-%s-1" % task, "cause": "c", "fix": "f", "owner": "implementer"}], "confidence": "high", "summary": "s"}))
            done(d, h)
        elif step == "fix":
            if "fix" not in os.environ.get("FAKE_ORCA_IDLE", ""):
                open(os.path.join(cwd, "src/feature_%s.py" % task.replace(".", "_")), "a").write("# fixed\n")
            done(d, h)
        elif step == "review" and os.environ.get("FAKE_ORCA_REVIEW"):
            for lens in re.findall(r'"(correctness|structure|lean)"', spec):
                harness(cwd, "hook", "review-stop", stdin=report("reviewer", {"task": task, "lens": lens, "verdict": "pass", "findings": [], "summary": "s"}))
            done(d, h)
        else:
            done(d, h)
    result = {"dispatch": {"dispatchId": d, "terminalHandle": h}}
    if rule and rule.get("play"):
        for message in state["queue"]:
            if message["type"] == "worker_done" and json.loads(message["payload"]).get("dispatchId") == d:
                message.update(body=rule["text"], payload=json.dumps({"dispatchId": d, "outcome": "failed"}))
elif args[:2] == ["repo", "add"]:
    result = {"repo": {"id": "repo1", "path": opt("--path")}}
elif args[:2] == ["worktree", "list"]:
    result = {"worktrees": state.get("worktrees", [])}
elif args[:2] == ["worktree", "create"]:
    name, repo = opt("--name"), opt("--repo")[len("path:"):]
    path = os.path.join(os.environ["FAKE_ORCA_WT"], name)
    subprocess.run(["git", "-C", repo, "worktree", "add", "-q", "-b", name, path, opt("--base-branch")], check=True)
    wt = {"id": "repo1::" + path, "path": path, "branch": "refs/heads/" + name, "displayName": name}
    state.setdefault("worktrees", []).append(wt)
    result = {"worktree": wt}
elif args[:2] == ["terminal", "create"]:
    state.setdefault("terminals", []).append(opt("--command"))
    result = {"terminal": {"handle": "term_launched_%d" % len(state["terminals"])}}
elif args[:2] == ["terminal", "read"]:
    result = {"terminal": {"tail": state.get("tails", {}).get(opt("--terminal"), [])}}
elif args[:2] == ["orchestration", "check"]:
    messages, state["queue"] = state["queue"], []
    result = {"deliveryId": "delivery_%d" % len(state["calls"]), "messages": messages}
elif args[:2] == ["orchestration", "reply"]:
    state.setdefault("replies", []).append([opt("--id"), opt("--body")])
    for h, d in list(state["held"].items()):
        done(d, h)
        del state["held"][h]
elif args[:2] == ["orchestration", "worker-show"]:
    result = {"dispatch": {"id": opt("--dispatch"), "status": "running"}}
    if opt("--dispatch") in state.get("failures", {}):
        result["dispatch"].update(status="failed", lastFailure=state["failures"][opt("--dispatch")])
elif args[:2] == ["orchestration", "worker-release"]:
    state.setdefault("released", []).append(opt("--dispatch"))
json.dump(state, open(state_path, "w"))
print(json.dumps({"ok": True, "result": result}))
