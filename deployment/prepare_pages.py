from pathlib import Path
import shutil,json
root=Path(__file__).resolve().parents[1]
public=root/'runtime/cloudflare-pages';public.mkdir(parents=True,exist_ok=True);target=public/'static'
shutil.copy2(root/'deployment/pages/_worker.js',public/'_worker.js')
# Copy only public assets. Never copy .env, database files, runtime or account data.
shutil.copytree(root/'static',target,dirs_exist_ok=True)
files=[p for p in public.rglob('*') if p.is_file()]
large=[str(p.relative_to(public)) for p in files if p.stat().st_size>25*1024*1024]
if large:raise SystemExit('Pages assets exceed 25 MiB: '+', '.join(large))
if len(files)>20000:raise SystemExit('Pages asset count exceeds the free limit')
(public/'_routes.json').write_text(json.dumps({'version':1,'include':['/*'],'exclude':['/static/*']},indent=2),encoding='utf8')
print(f'Prepared {len(files)} public files; no private data included')
