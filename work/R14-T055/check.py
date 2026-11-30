#!/usr/bin/env python3
"""Brew plugin checks with local state and a stub brew command."""
import json, os, pathlib, subprocess, sys, tempfile
ROOT=pathlib.Path(__file__).resolve().parents[2]; PLUGIN=ROOT/'plugins/brew/brew.plugin.zsh'

def execute(with_brew):
    with tempfile.TemporaryDirectory(prefix='brew-env-') as td:
        base=pathlib.Path(td); home=base/'home'; bin_dir=base/'bin'; prefix=base/'prefix'; cwd=base/'cwd'; home.mkdir(); cwd.mkdir(); prefix.mkdir()
        marker=cwd/'keep.txt'; marker.write_text('unchanged'); log=base/'argv.jsonl'
        if with_brew:
            bin_dir.mkdir(); stub=bin_dir/'brew'
            stub.write_text(f"#!{sys.executable}\nimport json,os,sys\nif sys.argv[1:]==['--prefix']: print(os.environ['FIXTURE_PREFIX']); raise SystemExit(0)\nwith open(os.environ['ARG_LOG'],'a') as f: f.write(json.dumps(sys.argv[1:])+'\\n')\n")
            stub.chmod(0o755)
        else:
            bin_dir.mkdir()
        path=f"{bin_dir}:/usr/bin:/bin"
        env=dict(os.environ,HOME=str(home),ZDOTDIR=str(home),PATH=path,ZSH=str(ROOT),ARG_LOG=str(log),FIXTURE_PREFIX=str(prefix),HOMEBREW_PREFIX='',BREW_LOCATION='' if with_brew else str(base/'missing-brew'))
        script=f"source {str(PLUGIN)!r}\nif (( $+aliases[ba] )); then eval 'ba'; eval 'bcfg'; eval 'bci demo'; else print missing-alias; fi\n"
        proc=subprocess.run(['zsh','-fic',script],cwd=cwd,env=env,text=True,capture_output=True)
        args=[json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
        result={'dependency':with_brew,'aliases_present':'missing-alias' not in proc.stdout,'argv':args,'exit':proc.returncode,'marker_before':'unchanged','marker_after':marker.read_text(),'path_has_local_sbin':str(prefix/'sbin') in env['PATH'],'stdout':proc.stdout,'stderr':proc.stderr}
        return result

success=execute(True); missing=execute(False)
assert success['aliases_present'] and success['argv']==[['autoremove'],['config'],['info','--cask','demo']] and success['exit']==0, success
assert not missing['aliases_present'] and missing['argv']==[] and missing['exit']==0, missing
assert success['marker_after']==missing['marker_after']=='unchanged', (success,missing)
print(json.dumps({'checks':[success,missing],'python':sys.version.split()[0],'zsh':subprocess.check_output(['zsh','--version'],text=True).strip()},indent=2))
