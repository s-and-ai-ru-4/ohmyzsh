#!/usr/bin/env python3
"""Regression and one-condition mutation check for man-command-line."""
import json, os, pathlib, subprocess, sys, tempfile
ROOT=pathlib.Path(__file__).resolve().parents[2]; SOURCE=ROOT/'plugins/man/man.plugin.zsh'

def exercise(plugin, buffer):
    with tempfile.TemporaryDirectory(prefix='man-regression-') as td:
        base=pathlib.Path(td); home=base/'home'; bin_dir=base/'bin'; home.mkdir(); bin_dir.mkdir(); log=base/'argv.jsonl'
        man=bin_dir/'man'; man.write_text(f"#!{sys.executable}\nimport json,os,sys\nwith open(os.environ['ARG_LOG'],'a') as f: f.write(json.dumps(sys.argv[1:])+'\\n')\n")
        man.chmod(0o755)
        env=dict(os.environ,HOME=str(home),ZDOTDIR=str(home),PATH=f"{bin_dir}:/usr/bin:/bin",ARG_LOG=str(log))
        script=f"source {str(plugin)!r}\nBUFFER={buffer!r}\nman-command-line\nprint -r -- RESULT:$BUFFER\n"
        proc=subprocess.run(['zsh','-fic',script],env=env,text=True,capture_output=True)
        args=[json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
        value=next((line[7:] for line in proc.stdout.splitlines() if line.startswith('RESULT:')),None)
        return {'input':buffer,'buffer_after':value,'man_argv':args,'exit':proc.returncode,'stdout':proc.stdout,'stderr':proc.stderr}

normal=exercise(SOURCE,'git status'); already=exercise(SOURCE,'man zsh')
assert normal['buffer_after']=='man git status' and normal['man_argv']==[['git-status']], normal
assert already['buffer_after']=='man zsh' and already['man_argv']==[], already
with tempfile.TemporaryDirectory(prefix='man-mutant-') as td:
    mutant=pathlib.Path(td)/'man.plugin.zsh'; content=SOURCE.read_text()
    original='[[ "$BUFFER" = man\\ * ]] && return'
    assert original in content, 'mutation anchor disappeared'
    mutant.write_text(content.replace(original,'[[ "$BUFFER" = man ]] && return',1))
    killed=exercise(mutant,'man zsh')
    assert killed['buffer_after']!='man zsh', 'one-condition mutant survived'
print(json.dumps({'checks':[normal,already], 'mutant_rejected':killed,'python':sys.version.split()[0],'zsh':subprocess.check_output(['zsh','--version'],text=True).strip()},indent=2))
