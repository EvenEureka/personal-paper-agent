from __future__ import annotations
import contextlib
import fcntl
import json
import shutil
import time
import uuid
from pathlib import Path
import httpx
from . import __version__
from . import providers, render
from .core import (AgentError, config, digest, input_snapshot, inspect_project, read_json,
                   write_json, local, validate_draft, bibliography_keys)


@contextlib.contextmanager
def project_lock(root):
    state=root/'.paperagent'; state.mkdir(exist_ok=True)
    with (state/'lock').open('w') as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as e:
            raise AgentError('Another process is working on this project') from e
        try:
            yield
        finally:
            fcntl.flock(f,fcntl.LOCK_UN)


class Run:
    def __init__(self, root, run_id=None, new=False):
        self.root=Path(root).resolve(); self.c=config(self.root)
        latest=self.root/'.paperagent/latest'
        if run_id is None and latest.exists() and not new:
            run_id=latest.read_text().strip()
        self.id=run_id or time.strftime('%Y%m%dT%H%M%S')+'-'+uuid.uuid4().hex[:8]
        if '/' in self.id or '..' in self.id:
            raise AgentError('Invalid run ID')
        self.path=self.root/'.paperagent/runs'/self.id
        if run_id is not None and not (self.path/'run.json').exists():
            raise AgentError(f'Run ID not found in this project: {run_id}')
        self.path.mkdir(parents=True,exist_ok=True)
        self.file=self.path/'run.json'
        self.state=read_json(self.file) if self.file.exists() else {
            'id':self.id,'version':__version__,'stages':{},'calls':[], 'created_at':time.time(),
            'status':'created','target':'draft'}
        latest.write_text(self.id)
        self.save()

    def save(self):
        write_json(self.file,self.state)

    def stage(self,name,key,fn,outputs):
        code_hash=digest({p.name:digest(p.read_bytes()) for p in Path(__file__).parent.glob('*.py')})
        key=digest([__version__,code_hash,key])
        old=self.state['stages'].get(name,{})
        valid=all((self.path/p).is_file() and digest((self.path/p).read_bytes())==h
                  for p,h in old.get('outputs',{}).items())
        if old.get('status')=='done' and old.get('key')==key and old.get('outputs') and valid:
            return
        self.state['stages'][name]={'status':'running','key':key,'started_at':time.time()}
        self.state['status']='running'; self.save()
        start=time.monotonic()
        try:
            fn()
            files=outputs() if callable(outputs) else outputs
            self.state['stages'][name].update(status='done',duration_seconds=time.monotonic()-start,
                outputs={str(p):digest((self.path/p).read_bytes()) for p in files})
        except BaseException as e:
            safe = str(e) if isinstance(e,AgentError) else type(e).__name__
            self.state['stages'][name].update(status='cancelled' if isinstance(e,KeyboardInterrupt) else 'failed',error=safe)
            self.state['status']='blocked'; self.save()
            raise
        self.save()

    def inspect(self):
        snap=input_snapshot(self.root,self.c)
        def work():
            report=inspect_project(self.root,self.c)
            write_json(self.path/'evidence.json',report)
        self.stage('inspect',snap,work,['evidence.json'])
        report=read_json(self.path/'evidence.json')
        errors=[i for i in report['issues'] if i['severity']=='error']
        if errors:
            raise AgentError('Evidence check failed: '+json.dumps(errors))
        return report

    def call(self,stage,payload,settings=None):
        settings=settings or self.c['model']; budget=self.c['budget']
        attempts=int(budget.get('max_retries',1))+1
        for attempt in range(attempts):
            if len(self.state['calls'])>=budget.get('max_calls',4):
                raise AgentError('Model call budget exhausted; increase budget explicitly to continue')
            size=len(json.dumps(payload).encode())
            if size>budget.get('max_input_bytes',100000):
                raise AgentError('Model input exceeds byte budget')
            # Reserve a conservative upper bound (UTF-8 bytes) rather than underestimating tokens.
            reserve=size+len(providers.SYSTEM.encode())+settings.get('max_output_tokens',6000)+512
            consumed=sum(x.get('reserved_tokens',0) for x in self.state['calls'])
            if consumed+reserve>budget.get('max_tokens',100000):
                raise AgentError('Conservative token budget exhausted')
            rates=settings.get('usd_per_million_tokens')
            if budget.get('max_usd') is not None and settings['provider']!='mock':
                if not rates:
                    raise AgentError('USD budget requires explicit token prices; unknown cost is not zero')
                estimated=reserve*max(rates.values())/1e6
                if sum(x.get('reserved_usd',0) for x in self.state['calls'])+estimated>budget['max_usd']:
                    raise AgentError('USD budget exhausted before dispatch')
            else:
                estimated=0
            call={'stage':stage,'provider':settings['provider'],'requested_model':settings.get('model'),
                  'status':'started','reserved_tokens':reserve,'reserved_usd':estimated,'cost_usd':None}
            self.state['calls'].append(call); self.save()
            try:
                result,usage=providers.invoke(stage,payload,settings)
                call.update(usage,status='done'); self.save()
                return result
            except (httpx.TimeoutException,httpx.NetworkError) as e:
                call.update(status='failed',error=type(e).__name__); self.save()
                if attempt==attempts-1:
                    raise AgentError('Provider timeout/network failure; resume preserves completed stages') from e
            except Exception as e:
                call.update(status='failed',error=type(e).__name__); self.save()
                raise

    def draft(self):
        self.state['target']='draft'; self.save()
        report=self.inspect(); evidence=report['evidence']
        p=self.c['project']
        contexts={name:local(self.root,name).read_text() for name in p.get('context',[])}
        payload={'project':{k:v for k,v in p.items() if k not in ('metrics','draft')},
                 'profile':self.c['profile'],'evidence':evidence,'context':contexts,
                 'bibliography_keys':sorted(bibliography_keys(self.root,self.c))}
        key={'payload':payload,'model':self.c['model'],'snapshot':report['snapshot']}
        researcher=self.c['model']['provider']=='researcher'
        def outline():
            value={'sections':[s['heading'] for s in p['draft']['sections']],
                   'figure_plan':sorted({e.get('group','Results') for e in evidence}),
                   'questions':p['draft'].get('questions',[])} if researcher else self.call('outline',payload)
            write_json(self.path/'outline.json',value)
        self.stage('outline',key,outline,['outline.json'])
        def drafting():
            d=p.get('draft') if researcher else self.call('draft',dict(payload,outline=read_json(self.path/'outline.json')))
            if not d:
                raise AgentError('researcher provider requires project.draft')
            claims,issues=validate_draft(d,evidence,bibliography_keys(self.root,self.c))
            write_json(self.path/'draft.json',{'snapshot':report['snapshot'],'content':d,
                'origin':'researcher' if researcher else self.c['model']['provider'],'issues':issues})
            write_json(self.path/'claims.json',claims)
        self.stage('draft',[key,read_json(self.path/'outline.json')],drafting,['draft.json','claims.json'])
        self.state['status']='drafted'; self.save()

    def require_current(self):
        if not (self.path/'draft.json').exists():
            raise AgentError('No draft. Run paperagent draft first.')
        draft_stage=self.state['stages'].get('draft',{})
        if draft_stage.get('status')!='done':
            raise AgentError('Draft stage is incomplete; resume drafting before build')
        for name,expected in draft_stage.get('outputs',{}).items():
            if not (self.path/name).is_file() or digest((self.path/name).read_bytes())!=expected:
                raise AgentError('Draft/claim artifact changed; edit project configuration then run draft')
        d=read_json(self.path/'draft.json')
        snap=input_snapshot(self.root,self.c)
        if d['snapshot']!=snap:
            old=d['snapshot']['sources']; new=snap['sources']
            changed=[k for k in old.keys()|new.keys() if old.get(k)!=new.get(k)]
            claims=read_json(self.path/'claims.json')
            evidence=read_json(self.path/'evidence.json')['evidence']
            ids={e['id'] for e in evidence if e['source_path'] in changed}
            impact={'changed_sources':changed,'config_changed':d['snapshot']['config']!=snap['config'],
                    'stale_claims':[x['id'] for x in claims if set(x['evidence_ids'])&ids],
                    'status':'blocked_pending_redraft'}
            write_json(self.path/'impact.json',impact)
            raise AgentError('Inputs changed: draft, figures, tables and PDF are stale. Run draft then build; see impact.json')
        return d

    def build(self):
        self.state['target']='build'; self.save()
        d=self.require_current(); report=self.inspect()
        ev=report['evidence']; out=self.path/'artifacts'
        claims,issues=validate_draft(d['content'],ev,bibliography_keys(self.root,self.c))
        def rendering():
            render.render(out,self.c,ev,d['content'],self.root)
        self.stage('render',[d,self.c['profile'],self.c['template'],ev],rendering,
                   lambda:[p.relative_to(self.path) for p in out.rglob('*') if p.is_file() and
                           p.suffix in ('.tex','.bib','.sty','.json','.png','.pdf') and p.name!='paper.pdf' and 'pages' not in p.parts])
        key=self.state['stages']['render']['outputs']
        self.stage('compile',key,lambda:render.compile_pdf(out,self.c['budget'].get('compile_timeout_seconds',120),
                   self.c['budget'].get('compile_attempts',1)),['artifacts/paper.pdf','artifacts/compile.log'])
        self.check()
        self.state['status']='built'; self.save()

    def check(self):
        d=self.require_current(); report=self.inspect()
        stage=self.state['stages'].get('render',{})
        for name,h in stage.get('outputs',{}).items():
            if not (self.path/name).is_file() or digest((self.path/name).read_bytes())!=h:
                raise AgentError('Rendered sources changed; rebuild before checking/exporting')
        compile_stage=self.state['stages'].get('compile',{})
        if compile_stage.get('status')!='done':
            raise AgentError('Build PDF before check')
        expected=compile_stage['outputs']['artifacts/paper.pdf']
        if digest((self.path/'artifacts/paper.pdf').read_bytes())!=expected:
            raise AgentError('PDF changed since compilation')
        checks=render.pdf_checks(self.path/'artifacts',self.c['template'].get('total_page_limit'))
        checks['issues']+=report['issues']+d['issues']
        checks['issues']+=[{'severity':'manual','code':'academic_review','message':'Claim links, supplied citations and statistical assumptions require researcher review.'}]
        checks['origin']=d['origin']; checks['live_model_calls']=sum(c['provider'] not in ('mock','researcher') for c in self.state['calls'])
        checks['model_calls']=len(self.state['calls'])
        costs=[c['cost_usd'] for c in self.state['calls']]
        checks['cost_usd']=sum(costs) if costs and all(c is not None for c in costs) else None
        checks['manual_review_items']=sum(i['severity']=='manual' for i in checks['issues'])
        checks['build_duration_seconds']=sum(s.get('duration_seconds',0) for s in self.state['stages'].values())
        checks['passed']=not any(i['severity']=='error' for i in checks['issues'])
        write_json(self.path/'checks.json',checks)
        if not checks['passed']:
            raise AgentError('Checks found errors; see checks.json')
        return checks

    def review(self):
        self.state['target']='review'; self.save()
        d=self.require_current(); report=self.inspect()
        settings=self.c.get('collaboration',{}).get('reviewer')
        if not settings:
            raise AgentError('Configure collaboration.reviewer with provider and model')
        payload={'project':{'goal':self.c['project'].get('goal',''), 'limitations':self.c['project'].get('limitations','')},
                 'evidence':report['evidence'],'draft':d['content'],'claims':read_json(self.path/'claims.json')}
        def work():
            review=self.call('review',payload,settings)
            if not isinstance(review.get('findings'),list) or not isinstance(review.get('summary'),str):
                raise AgentError('Review requires findings list and summary string')
            ids={e['id'] for e in report['evidence']}
            for finding in review['findings']:
                if finding.get('severity') not in ('error','warning','manual') or not isinstance(finding.get('message'),str):
                    raise AgentError('Malformed reviewer finding')
                if set(finding.get('evidence_ids',[]))-ids:
                    raise AgentError('Reviewer referenced unknown evidence')
            review['provider']=settings['provider']
            review['status']='advisory_not_scientific_validation'
            write_json(self.path/'review.json',review)
        self.stage('review',[payload,settings],work,['review.json'])

    def collaborate(self):
        try:
            self.draft(); self.build(); self.review()
            self.state['status']='reviewed'
        finally:
            self.state['target']='collaborate'; self.save()

    def export(self,destination):
        self.check()
        dest=Path(destination).resolve()
        if dest.exists():
            raise AgentError('Export destination already exists; refusing to overwrite')
        if dest.is_relative_to(self.root/'.paperagent'):
            raise AgentError('Export outside .paperagent')
        dest.mkdir(parents=True)
        out=self.path/'artifacts'
        for p in out.rglob('*'):
            if p.is_file() and p.suffix in ('.tex','.bib','.sty','.pdf','.png','.json'):
                target=dest/p.relative_to(out); target.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(p,target)
        for name in ('evidence.json','claims.json','outline.json','draft.json','checks.json','run.json'):
            shutil.copy2(self.path/name,dest/name)
        if (self.path/'review.json').exists():
            shutil.copy2(self.path/'review.json',dest/'review.json')
        snapshot=input_snapshot(self.root,self.c)
        for name in snapshot['sources']:
            target=dest/'inputs'/name; target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(local(self.root,name),target)
        write_json(dest/'inputs/paperagent.json',self.c)
        # Include the exact small engine, so rebuilding never depends on an unreleased PyPI package.
        engine=dest/'engine'; engine.mkdir()
        package=Path(__file__).parent
        shutil.copytree(package,engine/'paperagent',ignore=shutil.ignore_patterns('__pycache__'))
        (dest/'requirements.txt').write_text('matplotlib>=3.9,<4\nhttpx>=0.27,<1\npymupdf>=1.24,<2\n')
        (dest/'rebuild_figures.py').write_text(
            "import json, sys\nfrom pathlib import Path\nroot=Path(__file__).resolve().parent\n"
            "sys.path.insert(0,str(root/'engine'))\nfrom paperagent.render import figures\n"
            "report=json.loads((root/'evidence.json').read_text())\n"
            "config=json.loads((root/'inputs/paperagent.json').read_text())\n"
            "figures(root,report['evidence'],config['profile'])\n")
        (dest/'README.txt').write_text('Working draft; see checks.json for manual review items.\n'
            'Rebuild PDF: latexmk -pdf -pdflatex="pdflatex -no-shell-escape %O %S" paper.tex\n'
            'Rebuild figures: python -m pip install -r requirements.txt && python rebuild_figures.py\n'
            'Full rebuild: PYTHONPATH=engine python -m paperagent draft inputs\n'
            '              PYTHONPATH=engine python -m paperagent build inputs\n'
            'Model provider in inputs/paperagent.json remains explicit; researcher mode requires no credentials.\n'
            'No experiment scripts were executed. Supplied reference metadata has not been externally verified.\n')
        write_json(dest/'manifest.json',{str(p.relative_to(dest)):digest(p.read_bytes()) for p in dest.rglob('*') if p.is_file()})
        return dest
