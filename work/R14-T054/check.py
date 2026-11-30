#!/usr/bin/env python3
"""Python plugin quoting checks using harmless command stubs."""
import json, os, pathlib, subprocess, sys, tempfile
ROOT=pathlib.Path(__file__).resolve().parents[2]
PLUGIN=ROOT/'plugins/python/python.plugin.zsh'
with tempfile.TemporaryDirectory(prefix='python-quoting-') as td:
    base=pathlib.Path(td); home=base/'home'; bin_dir=base/'bin'; cwd=base/'cwd with spaces'; cwd.mkdir(parents=True); home.mkdir(); bin_dir.mkdir()
    (cwd/'unrelated.py').write_text('must remain unchanged'); target=cwd/'folder with spaces'; target.mkdir(); (target/'a*b.py').write_text('needle')
    log=base/'argv.jsonl'
    stub=bin_dir/'generic-stub'
    stub.write_text(f"#!{sys.executable}\nimport json,os,sys\nname=os.path.basename(sys.argv[0])\nwith open(os.environ['ARG_LOG'],'a') as f: f.write(json.dumps([name,*sys.argv[1:]])+'\\n')\n")
    stub.chmod(0o755)
    for name in ('find','grep','python3'):
        (bin_dir/name).symlink_to(stub)
    env=dict(os.environ,HOME=str(home),ZDOTDIR=str(home),PATH=f"{bin_dir}:/usr/bin:/bin",ZSH=str(ROOT),ARG_LOG=str(log),PYTHON_VENV_NAMES='')
    script=f"source {str(PLUGIN)!r}\neval \"pyfind\"\neval \"pygrep needle 'folder with spaces/*.py'\"\neval \"pyserver 0 --directory 'folder with spaces'\"\n"
    proc=subprocess.run(['zsh','-fic',script],cwd=cwd,env=env,text=True,capture_output=True)
    actual=[json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
    expected=[['find','.','-name','*.py'],['grep','-nr','--include=*.py','needle','folder with spaces/*.py'],['python3','-m','http.server','0','--directory','folder with spaces']]
    evidence={'expected_argv':expected,'actual_argv':actual,'exit':proc.returncode,'cwd':str(cwd),'unrelated_after':(cwd/'unrelated.py').read_text(),'stdout':proc.stdout,'stderr':proc.stderr}
    assert proc.returncode==0 and actual==expected, json.dumps(evidence,indent=2)
    assert evidence['unrelated_after']=='must remain unchanged', evidence
    print(json.dumps({'check':'quoted_path_and_wildcard','result':evidence,'python':sys.version.split()[0],'zsh':subprocess.check_output(['zsh','--version'],text=True).strip()},indent=2))
