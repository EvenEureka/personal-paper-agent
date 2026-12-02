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
from .delivery import write_gallery, verify_delivery
from .contracts import SCHEMAS
from .revision import validate_review, validate_revision, revision_diff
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
        progress=getattr(self,'progress',lambda *args: None)
        if old.get('status')=='done' and old.get('key')==key and old.get('outputs') and valid:
            progress(name,'cached')
            return
        progress(name,'running')
        self.state['stages'][name]={'status':'running','key':key,'started_at':time.time()}
        self.state['status']='running'; self.save()
        start=time.monotonic()
        try:
            fn()
            files=outputs() if callable(outputs) else outputs
            progress(name,'done')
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

    def call(self,stage,payload,settings=None, *, system_prompt=None):
        prompt = providers.SYSTEM if system_prompt is None else system_prompt
        settings=settings or self.c['model']; budget=self.c['budget']
        if settings['provider'] in ('codex-cli','claude-cli') and budget.get('max_usd') is not None:
            raise AgentError('Native CLI billing cannot enforce max_usd; use an API provider for dollar-budget enforcement')
        request_hash=digest({'stage':stage,'payload':payload,'settings':settings,
                             'system':prompt,'schema':SCHEMAS.get(stage)})
        for previous in reversed(self.state['calls']):
            if previous.get('status')=='done' and previous.get('request_hash')==request_hash:
                response=self.path/previous['response_path']
                if response.is_file() and digest(response.read_bytes())==previous.get('response_hash'):
                    return read_json(response)
        attempts=int(budget.get('max_retries',1))+1
        for attempt in range(attempts):
            if len(self.state['calls'])>=budget.get('max_calls',4):
                raise AgentError('Model call budget exhausted; increase budget explicitly to continue')
            size=len(json.dumps(payload).encode())
            if size>budget.get('max_input_bytes',100000):
                raise AgentError('Model input exceeds byte budget')
            # Reserve a conservative upper bound (UTF-8 bytes) rather than underestimating tokens.
            reserve=size+len(prompt.encode())+len(json.dumps(SCHEMAS.get(stage,{})).encode())+settings.get('max_output_tokens',6000)+512
            consumed=sum(x['input_tokens']+x['output_tokens']
                         if x.get('status')=='done' and isinstance(x.get('input_tokens'),int) and isinstance(x.get('output_tokens'),int)
                         else x.get('reserved_tokens',0) for x in self.state['calls'])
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
                  'status':'started','request_hash':request_hash,'reserved_tokens':reserve,'reserved_usd':estimated,'cost_usd':None}
            self.state['calls'].append(call); self.save()
            try:
                result,usage=(providers.invoke(stage,payload,settings) if system_prompt is None else
                              providers.invoke(stage,payload,settings,system_prompt=prompt))
                response=self.path/f'responses/{len(self.state["calls"]):04d}.json'
                write_json(response,result)
                call.update(usage,status='done',response_path=str(response.relative_to(self.path)),
                            response_hash=digest(response.read_bytes())); self.save()
                return result
            except (httpx.TimeoutException,httpx.NetworkError) as e:
                call.update(status='failed',error=type(e).__name__); self.save()
                if attempt==attempts-1:
                    raise AgentError('Provider timeout/network failure; resume preserves completed stages') from e
            except Exception as e:
                call.update(status='failed',error=type(e).__name__); self.save()
                raise

    def draft(self):
        if self.state.get('active_revision',0):
            raise AgentError('This run has revisions; start a new run to replace its original draft')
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
            try:
                claims,issues=validate_draft(d,evidence,bibliography_keys(self.root,self.c),
                    p.get('forbidden_claim_phrases',[]),p.get('strict_numeric_bindings',False))
            except AgentError as error:
                if researcher:
                    raise
                d=self.call('draft-repair',dict(payload,draft=d,validation_errors=[str(error)]))
                claims,issues=validate_draft(d,evidence,bibliography_keys(self.root,self.c),
                    p.get('forbidden_claim_phrases',[]),p.get('strict_numeric_bindings',False))
            write_json(self.path/'draft.json',{'snapshot':report['snapshot'],'content':d,
                'origin':'researcher' if researcher else self.c['model']['provider'],'issues':issues})
            write_json(self.path/'claims.json',claims)
            for dependent in ('render','compile','review'):
                if dependent in self.state['stages']:
                    self.state['stages'][dependent]['status']='stale'
        self.stage('draft',[key,read_json(self.path/'outline.json')],drafting,['draft.json','claims.json'])
        self.state['status']='drafted'; self.save()

    def content_path(self, name, revision=None):
        revision = self.state.get('active_revision', 0) if revision is None else revision
        return self.path / (f'revisions/{revision:03d}' if revision else '') / name

    def require_current(self):
        active = self.state.get('active_revision', 0)
        if not self.content_path('draft.json').exists():
            raise AgentError('No draft. Run paperagent draft first.')
        parent = None
        for index in range(active + 1):
            name = f'revision-{index:03d}' if index else 'draft'
            stage = self.state['stages'].get(name,{})
            if stage.get('status') != 'done':
                raise AgentError('Draft stage is incomplete; resume drafting before build')
            for filename, expected in stage.get('outputs',{}).items():
                artifact = self.path/filename
                if not artifact.is_file() or digest(artifact.read_bytes()) != expected:
                    raise AgentError('Draft/claim artifact changed; edit project configuration then run draft')
            current = read_json(self.content_path('draft.json', index))
            if index and current.get('parent_hash') != digest(parent):
                raise AgentError('Revision history does not match its parent draft')
            parent = current
        d = parent
        snap=input_snapshot(self.root,self.c)
        if d['snapshot']!=snap:
            old=d['snapshot']['sources']; new=snap['sources']
            changed=[k for k in old.keys()|new.keys() if old.get(k)!=new.get(k)]
            claims=read_json(self.content_path('claims.json'))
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
        claims,issues=validate_draft(d['content'],ev,bibliography_keys(self.root,self.c),self.c['project'].get('forbidden_claim_phrases',[]),self.c['project'].get('strict_numeric_bindings',False))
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
        if stage.get('status')!='done':
            raise AgentError('Rendered sources are stale; rebuild before checking/exporting')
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
        checks['active_revision']=self.state.get('active_revision',0)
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
        p = self.c['project']
        payload={'project':{k:v for k,v in p.items() if k not in ('metrics','draft')},
                 'evidence':report['evidence'],'draft':d['content'],
                 'context':{name:local(self.root,name).read_text() for name in p.get('context',[])},
                 'bibliography_keys':sorted(bibliography_keys(self.root,self.c)),
                 'claims':read_json(self.content_path('claims.json'))}
        index = self.state.get('active_revision',0)
        name = f'review-{index:03d}' if index else 'review'
        path = self.content_path('review.json')
        def work():
            review=validate_review(self.call('review',payload,settings),report['evidence'])
            review['provider']=settings['provider']
            review['status']='advisory_not_scientific_validation'
            review['draft_hash']=digest(d)
            write_json(path,review)
        self.stage(name,[payload,settings],work,[path.relative_to(self.path)])
        return read_json(path)

    def refine(self):
        """Run bounded editorial revisions; each accepted version remains immutable."""
        try:
            if not (self.path/'draft.json').exists():
                self.draft()
            limit = self.c['budget'].get('max_revisions',2)
            while True:
                d = self.require_current()
                self.build()
                review = self.review()
                index = self.state.get('active_revision',0)
                actionable = [f for f in review['findings'] if f['severity'] in ('error','warning')]
                manual = [f for f in review['findings'] if f['severity']=='manual']
                result = {'active_revision':index, 'max_revisions':limit,
                          'findings':review['findings'], 'review_provider':review['provider'],
                          'scientific_validation':False, 'draft_hash':digest(d),
                          'review_hash':digest(review),
                          'reviewer_hash':digest(self.c['collaboration']['reviewer'])}
                if not actionable:
                    result['status'] = 'needs_researcher' if manual else 'review_complete'
                    write_json(self.path/'refinement.json',result)
                    self.state['status']=result['status']
                    return result
                if index >= limit:
                    result['status']='revision_limit'
                    write_json(self.path/'refinement.json',result)
                    raise AgentError('Revision limit reached; unresolved findings are in refinement.json')
                writer = self.c.get('collaboration',{}).get('writer',self.c['model'])
                if writer['provider']=='researcher':
                    raise AgentError('Automatic revision needs collaboration.writer or a model writer; original draft retained')
                next_index = index+1
                folder = self.path/f'revisions/{next_index:03d}'
                report = self.inspect()
                payload = {'project':{k:v for k,v in self.c['project'].items() if k not in ('metrics','draft')},
                           'profile':self.c['profile'], 'draft':d['content'], 'review':review,
                           'evidence':report['evidence'],
                           'bibliography_keys':sorted(bibliography_keys(self.root,self.c))}
                # Cache paid responses before validation so rejected candidates remain auditable.
                def generate():
                    write_json(folder/'candidate.json',self.call('revise',payload,writer))
                self.stage(f'revision-response-{next_index:03d}',[payload,writer],generate,
                           [(folder/'candidate.json').relative_to(self.path)])
                candidate = read_json(folder/'candidate.json')
                def accept():
                    claims,issues=validate_revision(d['content'],candidate,report['evidence'],
                                                   bibliography_keys(self.root,self.c),self.c['project'].get('forbidden_claim_phrases',[]),self.c['project'].get('strict_numeric_bindings',False))
                    if candidate == d['content']:
                        raise AgentError('Revision made no progress; researcher intervention required')
                    issues.append({'severity':'manual','code':'revision_semantics',
                                   'message':'Review the editorial diff; structural guards do not prove unchanged meaning.'})
                    write_json(folder/'draft.json',{'snapshot':d['snapshot'],'content':candidate,
                        'origin':writer['provider'],'issues':issues,'parent_hash':digest(d)})
                    write_json(folder/'claims.json',claims)
                    (folder/'changes.diff').write_text(revision_diff(d['content'],candidate))
                outputs=[(folder/name).relative_to(self.path) for name in ('draft.json','claims.json','changes.diff')]
                self.stage(f'revision-{next_index:03d}',[d,candidate],accept,outputs)
                self.state['active_revision']=next_index
                for name in ('render','compile'):
                    if name in self.state['stages']:
                        self.state['stages'][name]['status']='stale'
                self.save()
        except BaseException as e:
            self.state['status']='blocked'
            write_json(self.path/'refinement.json',{'status':'blocked',
                'active_revision':self.state.get('active_revision',0),
                'reason':str(e) if isinstance(e,AgentError) else type(e).__name__,
                'unresolved_findings':locals().get('review',{}).get('findings',[]),
                'scientific_validation':False})
            raise
        finally:
            self.state['target']='refine'; self.save()

    def run(self):
        """User-facing end-to-end entry; resume retains this target after any failure."""
        try:
            if self.c.get('collaboration',{}).get('reviewer'):
                self.refine()
            else:
                self.draft(); self.build()
        finally:
            self.state['target']='run'; self.save()

    def collaborate(self):
        try:
            self.draft(); self.build(); self.review()
            self.state['status']='reviewed'
        finally:
            self.state['target']='collaborate'; self.save()

    def export(self,destination):
        self.check()
        if (self.path/'refinement.json').exists():
            outcome=read_json(self.path/'refinement.json')
            if outcome['status'] not in ('review_complete','needs_researcher'):
                raise AgentError('Refinement is incomplete; resolve findings and resume before export')
            index=self.state.get('active_revision',0)
            review_name=f'review-{index:03d}' if index else 'review'
            review_path=self.content_path('review.json')
            if (self.state['stages'].get(review_name,{}).get('status')!='done'
                    or not review_path.exists()
                    or outcome.get('draft_hash')!=digest(self.require_current())
                    or outcome.get('review_hash')!=digest(read_json(review_path))
                    or outcome.get('reviewer_hash')!=digest(self.c.get('collaboration',{}).get('reviewer'))):
                raise AgentError('Refinement review is stale or changed; resume refinement before export')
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
        for name in ('evidence.json','outline.json','checks.json','run.json'):
            shutil.copy2(self.path/name,dest/name)
        for name in ('draft.json','claims.json','review.json'):
            source=self.content_path(name)
            if source.exists():
                if name=='review.json' and read_json(source).get('draft_hash')!=digest(self.require_current()):
                    continue
                shutil.copy2(source,dest/name)
        if (self.path/'revisions').exists():
            shutil.copytree(self.path/'revisions',dest/'history/revisions')
            for name in ('draft.json','claims.json','review.json'):
                if (self.path/name).exists():
                    shutil.copy2(self.path/name,dest/'history'/name)
        if (self.path/'responses').exists():
            shutil.copytree(self.path/'responses',dest/'responses')
        if (self.path/'refinement.json').exists():
            shutil.copy2(self.path/'refinement.json',dest/'refinement.json')
        snapshot=input_snapshot(self.root,self.c)
        for name in snapshot['sources']:
            target=dest/'inputs'/name; target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(local(self.root,name),target)
        export_config=json.loads(json.dumps(self.c))
        # Make a full source rebuild reproduce the accepted version without paid calls.
        export_config['project']['draft']=self.require_current()['content']
        export_config['model']={'provider':'researcher','model':None}
        write_json(dest/'inputs/paperagent.json',export_config)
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
            'The exported configuration uses the accepted draft in researcher mode; no model credentials required.\n'
            'No experiment scripts were executed. Supplied reference metadata has not been externally verified.\n')
        from .traceability import trace, questions
        write_json(dest/'trace.json',trace(self.root,run_id=self.id))
        write_json(dest/'researcher-questions.json',questions(self.root,run_id=self.id))
        write_gallery(dest)
        write_json(dest/'manifest.json',{str(p.relative_to(dest)):digest(p.read_bytes()) for p in dest.rglob('*') if p.is_file()})
        delivery = verify_delivery(dest)
        if not delivery['passed']:
            raise AgentError('Export delivery validation failed')
        return dest
