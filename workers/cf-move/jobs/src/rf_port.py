# Port of record_final.yml's write job: apply graded finals, rebuild, report. Never prints keys.
import io, os, sys, json, hashlib, runpy, contextlib
RES = {"exit": 0, "applied": False, "built": False, "held": [], "log": []}
def log(s): RES["log"].append(str(s)[:300])
def done(code):
    RES["exit"] = code
    json.dump(RES, open("/tmp/_rf_result.json", "w")); sys.exit(code)
def py(script, *args, env=None):
    out, err = io.StringIO(), io.StringIO()
    old_argv, old_env = sys.argv, dict(os.environ)
    sys.argv = [script] + list(args)
    if env: os.environ.update(env)
    rc = 0
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            runpy.run_path(script, run_name="__main__")
    except SystemExit as e:
        rc = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    except Exception as e:
        rc = 1; err.write("EXC %s\n" % type(e).__name__)
    finally:
        sys.argv = old_argv; os.environ.clear(); os.environ.update(old_env)
    return rc, out.getvalue(), err.getvalue()
WATCH = ["manifest.json", "history.json", "record_request.json", "record_done.json"]
def sig():
    h = hashlib.sha256()
    for f in WATCH:
        try: h.update(open(f, "rb").read())
        except Exception: h.update(b"-")
    return h.hexdigest()
if os.environ.get("RF_SKIP"):
    log("backoff: same queued request attempted recently - no paid re-pull"); done(0)
before = sig()
rc, o, e = py("scripts/record_final.py")
log("record_final rc=%s %s" % (rc, (o.strip().splitlines() or [""])[-1][:120]))
if rc != 0:
    RES["held"].append("record_final rc=%s" % rc); log((e.strip().splitlines() or [""])[-1][:200]); done(rc)
if sig() == before:
    log("nothing pending"); done(0)
RES["applied"] = True
rc, o, e = py("scripts/build_history.py", "history.json")
if rc != 0:
    log("build_history rc=%s" % rc); done(rc)
rc, o, e = py("scripts/_build_nocanon_v2.py", "manifest.json", "index.html", env={"RP_REFRESH": "1"})
if rc != 0:
    log("builder rc=%s" % rc); RES["held"].append("builder rc=%s" % rc); done(rc)
RES["built"] = True
done(0)
