#!/usr/bin/env python3
"""Podman alias state-transition checks without a container runtime."""
import json, os, pathlib, subprocess, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/podman/podman.plugin.zsh"

def run(case, code):
    with tempfile.TemporaryDirectory(prefix="podman-state-") as td:
        base=pathlib.Path(td); home=base/'home'; bin_dir=base/'bin'; cache=base/'cache'
        (cache/'completions').mkdir(parents=True); (cache/'completions'/'_podman').write_text('# fixture')
        home.mkdir(); bin_dir.mkdir(); marker=base/'unrelated.txt'; marker.write_text('keep me')
        log=base/'argv.jsonl'; stub=bin_dir/'podman'
        stub.write_text(f"#!{sys.executable}\nimport json,os,sys\nwith open(os.environ['ARG_LOG'],'a') as f: f.write(json.dumps(sys.argv[1:])+'\\n')\nsys.exit(125 if sys.argv[1:3]==['container','inspect'] and sys.argv[-1:] == ['missing'] else 0)\n")
        stub.chmod(0o755)
        env=dict(os.environ,HOME=str(home),ZDOTDIR=str(home),PATH=f"{bin_dir}:/usr/bin:/bin",ZSH=str(ROOT),ZSH_CACHE_DIR=str(cache),ARG_LOG=str(log))
        script=f"source {str(PLUGIN)!r}\n{code}\n"
        proc=subprocess.run(['zsh','-fic',script],env=env,text=True,capture_output=True)
        args=[json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
        args=[argv for argv in args if argv != ['completion','zsh']]
        state={'marker_before':'keep me','marker_after':marker.read_text(),'cache_files':sorted(str(p.relative_to(base)) for p in cache.rglob('*') if p.is_file())}
        return {'case':case,'args':args,'exit':proc.returncode,'state':state,'stdout':proc.stdout,'stderr':proc.stderr}

before=run('podman_aliases',"eval 'pbl Dockerfile -t demo'\neval 'pcin demo'\neval 'pcls --all'")
assert before['args']==[['build','Dockerfile','-t','demo'],['container','inspect','demo'],['container','ls','--all']], before
assert before['state']['marker_after']=='keep me', before
failure=run('inspect_missing_container',"eval 'pcin missing'")
assert failure['args']==[['container','inspect','missing']] and failure['exit']==125, failure
assert failure['state']['marker_after']=='keep me', failure
print(json.dumps({'checks':[before,failure],'python':sys.version.split()[0],'zsh':subprocess.check_output(['zsh','--version'],text=True).strip()},indent=2))
