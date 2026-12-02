import argparse
import json
import sys
from pathlib import Path
from .core import AgentError, write_json, config, inspect_project, read_json, input_snapshot
from .runner import Run, project_lock
from .delivery import verify_delivery
from . import __version__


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
    parser.add_argument('--version',action='version',version='%(prog)s '+__version__)
    sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('init'); p.add_argument('project',nargs='?',default='.'); p.add_argument('--demo',action='store_true'); p.add_argument('--interactive',action='store_true'); p.add_argument('--template',default='neurips2026',choices=['neurips2026'])
    for name in ('inspect','draft','build','check','review','collaborate','refine','run'):
        p=sub.add_parser(name); p.add_argument('project',nargs='?',default='.')
    p=sub.add_parser('team-audit'); p.add_argument('project',nargs='?',default='.'); p.add_argument('--run-id')
    p=sub.add_parser('team'); p.add_argument('project',nargs='?',default='.'); p.add_argument('--rounds',type=int,default=1); p.add_argument('--live',action='store_true'); p.add_argument('--run-id')
    p=sub.add_parser('resume'); p.add_argument('run_id',nargs='?'); p.add_argument('--project',default='.')
    p=sub.add_parser('export'); p.add_argument('run_id',nargs='?'); p.add_argument('--project',default='.'); p.add_argument('--output',required=True)
    p=sub.add_parser('verify-export'); p.add_argument('directory')
    p=sub.add_parser('eval-init'); p.add_argument('spec'); p.add_argument('--output',required=True)
    p=sub.add_parser('eval-run'); p.add_argument('directory'); p.add_argument('--live',action='store_true'); p.add_argument('--retry-failed',action='store_true')
    for name in ('status','doctor'):
        p=sub.add_parser(name); p.add_argument('project',nargs='?',default='.'); p.add_argument('--json',action='store_true')
    p=sub.add_parser('configure'); p.add_argument('project',nargs='?',default='.'); p.add_argument('--provider',required=True,choices=['mock','openai','anthropic','gemini','codex-cli','claude-cli']); p.add_argument('--model')
    p=sub.add_parser('add-evidence'); p.add_argument('project',nargs='?',default='.')
    for name in ('id','source','pointer','unit','dataset','metric','condition'):
        p.add_argument('--'+name,required=True)
    p=sub.add_parser('scan'); p.add_argument('project',nargs='?',default='.'); p.add_argument('--source',required=True)
    p=sub.add_parser('import-evidence'); p.add_argument('project',nargs='?',default='.'); p.add_argument('--source',required=True)
    p.add_argument('--select',action='append',required=True); p.add_argument('--expected-sha256'); p.add_argument('--metric')
    for name in ('unit','dataset','condition'): p.add_argument('--'+name,required=True)
    for name in ('trace','impact','questions'):
        p=sub.add_parser(name); p.add_argument('project',nargs='?',default='.'); p.add_argument('--run-id')
        if name=='trace': p.add_argument('--evidence')
    p=sub.add_parser('answer'); p.add_argument('project',nargs='?',default='.'); p.add_argument('--id',required=True); p.add_argument('--text',required=True)
    args=parser.parse_args(argv)
    try:
        if args.command=='team-audit':
            from .team_audit import audit
            result=audit(args.project,args.run_id)
        elif args.command=='team':
            from .team import execute
            result=execute(args.project,rounds=args.rounds,live=args.live,run_id=args.run_id)
            print(json.dumps(result,indent=2,ensure_ascii=False))
            return 1 if result['status']=='blocked' else 0
        elif args.command in ('trace','impact','questions'):
            from . import traceability
            if args.command=='trace': result=traceability.trace(args.project,args.evidence,args.run_id)
            else: result=getattr(traceability,args.command)(args.project,args.run_id)
        elif args.command=='answer':
            from .traceability import answer
            with project_lock(Path(args.project).resolve()):
                result=answer(args.project,args.id,args.text)
        elif args.command=='scan':
            from .importing import scan
            result=scan(args.project,args.source)
        elif args.command=='import-evidence':
            from .importing import import_evidence
            with project_lock(Path(args.project).resolve()):
                result=import_evidence(args.project,args.source,args.select,unit=args.unit,dataset=args.dataset,
                    condition=args.condition,metric=args.metric,expected_sha256=args.expected_sha256)
        elif args.command in ('status','doctor'):
            from . import onboarding
            result=getattr(onboarding,args.command)(args.project)
            if args.json:
                print(json.dumps(result,indent=2,ensure_ascii=False))
            elif args.command=='doctor':
                for check in result['checks']:
                    print(('OK   ' if check['ok'] else 'FAIL ')+check['name'])
                    if not check['ok']: print('     '+check['fix'])
                print('Model access was not tested; no network call made.')
            else:
                for key,value in result.items():
                    print(f'{key}: {json.dumps(value,ensure_ascii=False) if isinstance(value,(dict,list)) else value}')
            return 1 if args.command=='doctor' and not result['ready'] else 0
        elif args.command in ('configure','add-evidence'):
            from . import onboarding
            with project_lock(Path(args.project).resolve()):
                if args.command=='configure':
                    result=onboarding.configure(args.project,args.provider,args.model)
                else:
                    result=onboarding.add_evidence(args.project,**{k:getattr(args,k) for k in ('id','source','pointer','unit','dataset','metric','condition')})
        elif args.command=='eval-init':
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
            from .onboarding import setup
            result=setup(args.project,args.template,demo=args.demo,interactive=args.interactive)
        elif args.command=='inspect':
            result=inspect_project(Path(args.project),config(args.project))
            print(json.dumps(result,indent=2,ensure_ascii=False))
            return 1 if any(i['severity']=='error' for i in result['issues']) else 0
        else:
            root=Path(args.project).resolve()
            if args.command in ('resume','export') and args.run_id is None and not (root/'.paperagent/latest').exists():
                raise AgentError('No run to resume/export. Start with paperagent run PROJECT')
            if args.command=='run':
                from .onboarding import doctor
                diagnosis=doctor(root)
                if not diagnosis['ready']:
                    raise AgentError('Preflight failed. Run paperagent doctor PROJECT for fixes; no model call made')
            with project_lock(root):
                run=Run(root,getattr(args,'run_id',None))
                if args.command in ('draft','refine','run') and (run.path/'draft.json').exists():
                    previous=read_json(run.path/'draft.json')['snapshot']
                    if previous!=input_snapshot(root,run.c) or (args.command=='draft' and run.state.get('active_revision',0)):
                        prior=run.id
                        run=Run(root,new=True)
                        run.state['previous_run']=prior; run.save()
                run.progress=lambda stage,event: print(f'  {stage}: {event}',file=sys.stderr,flush=True)
                print(f'{args.command}: run {run.id}',file=sys.stderr)
                if args.command=='resume':
                    target=run.state.get('target','draft')
                    # Draft only when missing/stale; completed calls are retained.
                    if target=='team':
                        raise AgentError('Use paperagent team PROJECT --run-id ID with the original --rounds and --live settings')
                    elif target=='run':
                        run.run()
                    elif target=='refine':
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
                    exported=run.export(args.output)
                else:
                    getattr(run,args.command)()
                result={'run_id':run.id,'status':run.state['status'],'output':str(run.path),
                        'model_calls':len(run.state['calls']),
                        'cost_usd': 'unknown' if not run.state['calls'] or any(c['cost_usd'] is None for c in run.state['calls'])
                         else sum(c['cost_usd'] for c in run.state['calls'])}
                pdf=run.path/'artifacts/paper.pdf'
                result['pdf']=str(pdf) if pdf.exists() else None
                if args.command=='export':
                    result['export']=str(exported)
                    result['pdf']=str(exported/'paper.pdf')
        print(json.dumps(result,indent=2,ensure_ascii=False)); return 0
    except EOFError:
        print('Setup cancelled: terminal input ended; rerun init --interactive.',file=sys.stderr); return 1
    except KeyboardInterrupt:
        print('Cancelled; completed stages retained. Resume the run to continue.',file=sys.stderr); return 130
    except (AgentError,OSError,KeyError,ValueError,TypeError) as e:
        print(f'paperagent: {e}',file=sys.stderr); return 1


if __name__=='__main__':
    sys.exit(main())
