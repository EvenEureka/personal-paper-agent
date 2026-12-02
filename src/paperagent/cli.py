import argparse
import json
import sys
from pathlib import Path
from .core import AgentError, write_json, config, inspect_project, read_json, input_snapshot
from .runner import Run, project_lock
from .delivery import verify_delivery


def init(root,template):
    root=Path(root).resolve(); root.mkdir(parents=True,exist_ok=True)
    dest=root/'paperagent.json'
    if dest.exists():
        raise AgentError('paperagent.json already exists; not overwritten')
    write_json(dest,{'version':1,'project':{'title':'Working draft','authors':'TODO authors',
        'goal':'TODO research question','methods':'','limitations':'TODO limitations','metrics':[], 'context':[]},
        'profile':{'language':'English','tone':'precise, cautious','plot_color':'#286b94'},
        'template':{'name':template,'mode':'preprint','total_page_limit':None},
        'model':{'provider':'mock','model':'mock-v1','timeout_seconds':60,'max_output_tokens':6000},
        'budget':{'max_calls':4,'max_tokens':100000,'max_input_bytes':100000,'max_retries':1,
                  'max_usd':None,'compile_timeout_seconds':120,'compile_attempts':1}})
    return {'config':str(dest),'next':'Configure project.metrics and methods, then inspect'}


def main(argv=None):
    parser=argparse.ArgumentParser(prog='paperagent',description='Evidence-grounded experiment-to-paper CLI')
    sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('init'); p.add_argument('project'); p.add_argument('--template',default='neurips2026',choices=['neurips2026'])
    for name in ('inspect','draft','build','check','review','collaborate','refine'):
        p=sub.add_parser(name); p.add_argument('project')
    p=sub.add_parser('resume'); p.add_argument('run_id'); p.add_argument('--project',default='.')
    p=sub.add_parser('export'); p.add_argument('run_id'); p.add_argument('--project',default='.'); p.add_argument('--output',required=True)
    p=sub.add_parser('verify-export'); p.add_argument('directory')
    p=sub.add_parser('eval-init'); p.add_argument('spec'); p.add_argument('--output',required=True)
    p=sub.add_parser('eval-run'); p.add_argument('directory'); p.add_argument('--live',action='store_true'); p.add_argument('--retry-failed',action='store_true')
    args=parser.parse_args(argv)
    try:
        if args.command=='eval-init':
            from .evaluation import freeze
            result=freeze(args.spec,args.output)
        elif args.command=='eval-run':
            from .evaluation import execute
            result=execute(args.directory,live=args.live,retry_failed=args.retry_failed)
            print(json.dumps(result,indent=2,ensure_ascii=False))
            return 1 if result['failed'] else 0
        elif args.command=='verify-export':
            result=verify_delivery(args.directory)
            print(json.dumps(result,indent=2,ensure_ascii=False))
            return 0 if result['passed'] else 1
        elif args.command=='init':
            result=init(args.project,args.template)
        elif args.command=='inspect':
            result=inspect_project(Path(args.project),config(args.project))
            print(json.dumps(result,indent=2,ensure_ascii=False))
            return 1 if any(i['severity']=='error' for i in result['issues']) else 0
        else:
            root=Path(args.project).resolve()
            with project_lock(root):
                run=Run(root,getattr(args,'run_id',None))
                if args.command in ('draft','refine') and (run.path/'draft.json').exists():
                    previous=read_json(run.path/'draft.json')['snapshot']
                    if previous!=input_snapshot(root,run.c) or (args.command=='draft' and run.state.get('active_revision',0)):
                        prior=run.id
                        run=Run(root,new=True)
                        run.state['previous_run']=prior; run.save()
                print(f'{args.command}: run {run.id}',file=sys.stderr)
                if args.command=='resume':
                    target=run.state.get('target','draft')
                    # Draft only when missing/stale; completed calls are retained.
                    if target=='refine':
                        run.refine()
                    elif target=='collaborate':
                        run.collaborate()
                    elif target=='review':
                        run.review()
                    elif target=='build':
                        run.require_current(); run.build()
                    else:
                        run.draft()
                elif args.command=='export':
                    run.export(args.output)
                else:
                    getattr(run,args.command)()
                result={'run_id':run.id,'status':run.state['status'],'output':str(run.path),
                        'model_calls':len(run.state['calls']),
                        'cost_usd': 'unknown' if not run.state['calls'] or any(c['cost_usd'] is None for c in run.state['calls'])
                         else sum(c['cost_usd'] for c in run.state['calls'])}
        print(json.dumps(result,indent=2,ensure_ascii=False)); return 0
    except KeyboardInterrupt:
        print('Cancelled; completed stages retained. Resume the run to continue.',file=sys.stderr); return 130
    except (AgentError,FileNotFoundError,KeyError,ValueError,TypeError) as e:
        print(f'paperagent: {e}',file=sys.stderr); return 1


if __name__=='__main__':
    sys.exit(main())
