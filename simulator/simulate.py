from argparse import ArgumentParser
from pathlib import Path
import json,time
from engine.facts import ROUTES
from engine.export import build
from engine.verify import verify

def create(dest,profile,count,seed,choices,media,slices,progress=print):
    dest=Path(dest).resolve()
    if dest.exists():raise FileExistsError(dest)
    tmp=dest.with_name('.pending-'+dest.name+'-'+str(time.time_ns()))
    summary=build(tmp,count,seed,profile,choices,slices,media if profile in ('standard','clinical') else 0,progress)
    checks=verify(tmp)
    (tmp/'verified.json').write_text(json.dumps(checks,indent=2),'utf8')
    tmp.rename(dest)
    return checks

if __name__=='__main__':
    cli=ArgumentParser(description='ECFL 仿真数据引擎')
    cli.add_argument('--profile',choices=['clinical','standard','fault','scale'],default='standard')
    cli.add_argument('--count',type=int,default=16)
    cli.add_argument('--seed',type=int,default=202612)
    cli.add_argument('--media',type=int,default=0)
    cli.add_argument('--slices',type=int,default=16)
    cli.add_argument('--routes',nargs='+',choices=list(ROUTES))
    cli.add_argument('--output',type=Path)
    cli.add_argument('--verify',type=Path)
    a=cli.parse_args()
    if a.verify:print(verify(a.verify))
    else:
        folder=a.output or Path('runs')/(a.profile+'-'+str(time.time_ns()))
        print(create(folder,a.profile,a.count,a.seed,a.routes or list(ROUTES),a.media,a.slices))
        print(folder.resolve())
