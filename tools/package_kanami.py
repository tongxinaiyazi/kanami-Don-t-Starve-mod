"""Build runtime and editable-source packages from explicit project roots."""
import argparse, hashlib, json, re, shutil, zipfile
from pathlib import Path
PROJECT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--snapshot', type=Path, help='Package source and art from an exported Git tree.')
args=parser.parse_args()
ROOT=args.snapshot.resolve(strict=True) if args.snapshot is not None else PROJECT
MOD=ROOT/'mods/klbq_kanami'
SOURCE_MOD=PROJECT/'mods/klbq_kanami'
OUT=PROJECT/'dist';OUT.mkdir(exist_ok=True)
runtime=[(p,p.relative_to(MOD).as_posix()) for p in MOD.rglob('*') if p.is_file() and not p.name.startswith('.')]
assert any(n=='modinfo.lua' for _,n in runtime) and any(n=='modmain.lua' for _,n in runtime)

# A trial ZIP is a separate local build, never a source for the uploader.
def check_release_runtime(entries):
 markers=(b'KLBQ_KANAMI_TRIAL_ONLY', b'klbq_trial')
 bad=[]
 for path,name in entries:
  if not name.endswith('.lua'):continue
  data=path.read_bytes()
  if (name=='modinfo.lua' and b'-trial' in data) or 'klbq_trial' in name or any(marker in data for marker in markers) or re.search(rb'AddKey(?:Up|Down)Handler\s*\(\s*(?:G\.|GLOBAL\.)?KEY_[KL]\s*,',data):
   bad.append(name)
 if bad:
  raise SystemExit('发布已中止。请先移除香奈美测试版的 K 满条件和 L 免费改线洗点功能。涉及文件 '+', '.join(bad))
 if any(OUT.glob('klbq_kanami_trial*.zip')):
  print('发布提醒：测试版有 K 满条件和 L 免费改线洗点功能，请勿上传 trial 包。已检查本次正式运行文件。')

check_release_runtime(runtime)

version_match=re.search(r'^version\s*=\s*"([0-9.]+)"', (MOD/'modinfo.lua').read_text(encoding='utf-8'), re.MULTILINE)
if version_match is None:raise ValueError('Missing mod version in modinfo.lua')
VERSION=version_match.group(1)
RELEASE_REL='发布资料/klbq_kanami_v'+VERSION.replace('.','_')
PUBLISH=Path('D:/SOFTWARE/DSTWorkshop/klbq_kanami')
PUBLISH_MANIFEST=PUBLISH.parent/'kanami-current-release.json'

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def archive(path,entries):
 with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for source,name in sorted(entries,key=lambda x:x[1]):z.write(source,name)
 with zipfile.ZipFile(path) as z:
  assert z.testzip() is None
 return {'file':path.name,'bytes':path.stat().st_size,'sha256':digest(path),'entries':len(entries)}

manifest={'version':VERSION,'runtime_files':{n:digest(p) for p,n in runtime},'packages':[]}
manifest['packages'].append(archive(OUT/f'klbq_kanami-{VERSION}-dst.zip',runtime))
engineering=[(p,'mods/klbq_kanami/'+n) for p,n in runtime]
own_tools={'build_kanami_assets.py','kanami_score_fx.py','kanami_shot_fx.py','deploy_kanami.ps1','inspect_dst_assets.py',
           'kanami_client_qa.py','prepare_kanami_client.py','package_kanami.py','render_kanami_rig.py',
           'run_kanami_engine.py','run_kanami_void.py','qa_imprint_visual.py',
           'build_kanami_body_v2.py','promote_kanami_body_v2.py','audit_kanami_body.py',
           'build_kanami_template.py','paint_kanami_template.py','paint_kanami_redraw.py','draw_kanami_cut_paper.py',
           'paint_kanami_turnaround.py',
           'test_build_kanami_template.py',
           'build_kanami_region_score.py','build_kanami_imprint_turf.py',
           'build_kanami_farm_bed.py','build_kanami_search.py','build_kanami_vault.py',
           'build_kanami_defenses.py','build_kanami_defense_catalog.py','build_kanami_terminal_halves.py',
           'compare_kanami_native_body.py','register_kanami_legs_v2.py','assemble_kanami_body_v2.py',
           'render_kanami_body_v2.py','preview_body_contract.py','preview_body_joints.py',
           'calibrate_kanami_face.py','audit_kanami_connections.py',
           'retarget_kanami_body.py','derive_kanami_joint_contract.py','check_kanami_joint_poses.py',
           'test_kanami_arm_proportions.py','test_kanami_face_registration.py','test_kanami_joint_registration.py',
           'test_build_kanami_body_v2.py','test_render_kanami_body_v2.py',
           'test_run_kanami_engine_candidate.py','test_deploy_kanami.py','README-body-v2.md'}
# Shared art and tests live outside the separately deployable runtime trees.
include_awakening=(MOD/'scripts/components/klbq_evolution.lua').is_file()
awakening_files={
 'tests/gameplay/test_evolution.py','tests/engine_mod/awakening.lua',
 'tests/engine_mod/evolution.lua','tests/engine_mod/evolution_forest.lua',
 'art/klbq_kanami/awakening-actions.png','art/klbq_kanami/awakening-book.png',
 'art/klbq_kanami/evolution-icons.png','art/klbq_kanami/evolution-thrall.png',
 'art/klbq_kanami/evolution-tree-layout.png',
}
for folder in ['art/klbq_kanami','tools','tests/gameplay','tests/engine_mod','tests/void_mod','tests/client_mod',
               RELEASE_REL]:
 for p in (ROOT/folder).rglob('*'):
  if not p.is_file():continue
  rel=p.relative_to(ROOT)
  if not include_awakening and (rel.as_posix() in awakening_files or 'klbq_evo' in rel.parts):continue
  if any(x in rel.parts for x in ['references','python-deps','__pycache__','history']):continue
  if 'drafts' in rel.parts and rel.as_posix()!='art/klbq_kanami/drafts/香奈美-背面-后发覆裙.png':continue
  if p.suffix in ['.log','.pyc','.pyd','.dll','.whl']:continue
  if p.name in ['paper-turnaround-v1.png','ghost-native.png','rig-preview.png']:continue
  if p.name.startswith('concept-') or p.name in ['registered-contact.png','registered-hands-contact.png']:continue
  if folder=='tools' and p.name not in own_tools:continue
  engineering.append((p,rel.as_posix()))
# Only current, reviewable documentation belongs in the engineering handoff.
# Internal continuation notes and old failed-run reports remain in the workspace.
for name in ['README.md','AGENTS.md','.gitignore','.gitattributes',
             'docs/BUILDING.md','docs/kanami-spec.md','docs/kanami-assets.json',
             'docs/superpowers/plans/2026-10-28-kanami-implementation.md',
             'docs/superpowers/plans/2026-11-02-imprint-materials.md',
             'docs/superpowers/specs/2026-11-02-kanami-terminal-design.md',
             'docs/reports/verification.md','docs/reports/void-compatibility.md',
             'docs/reports/body-v2-2026-11-10.md','docs/reports/body-v2-compiled-readback.json',
             'docs/reports/joint-rebind-2026-11-10.md','docs/reports/joint-rebind-readback.json',
             'docs/reports/profile-work-2026-11-12.md',
             'docs/reports/fate-config-2026-11-01.md',
             'docs/reports/crossbow-launch-2026-11-01.md',
             'docs/reports/terminal-integration-2026-11-02.md',
             'docs/reports/imprint-materials-2026-11-02.md',
             'docs/reports/body-v2-latest.png','docs/reports/joint-rebind-latest.png',
             'docs/reports/kanami-turnaround-2026-12-03.md','docs/reports/kanami-turnaround-checks.json',
             'docs/reports/kanami-front-run-compare.webp','docs/reports/kanami-turnaround-run.webp',
             'docs/reports/kanami-turnaround-actions.png','docs/reports/kanami-turnaround-compare.png',
             'docs/reports/kanami-motion-preview/00-idle-compare.png',
             f'docs/kanami-workshop-v{VERSION}.md','docs/香奈美模组介绍.md',
             f'docs/reports/release-{VERSION}.md']:
 engineering.append((ROOT/name,name))
for preview in (ROOT/'docs/reports/kanami-motion-preview').glob('*.webp'):
 engineering.append((preview,preview.relative_to(ROOT).as_posix()))
manifest['packages'].append(archive(OUT/f'klbq_kanami-{VERSION}-source-art.zip',engineering))
# Stable uploader directory. Only files recorded by this publisher may be
# replaced or retired; project source, saves and historical packages stay put.
previous={}
if PUBLISH_MANIFEST.exists():
 previous=json.loads(PUBLISH_MANIFEST.read_text(encoding='utf-8'))
 assert previous['source']==str(SOURCE_MOD) and previous['directory']==str(PUBLISH)
assert PUBLISH.resolve()==PUBLISH.absolute(), 'Linked publish directory'
existing=list(PUBLISH.rglob('*')) if PUBLISH.exists() else []
for p in existing:
 assert p.resolve().is_relative_to(PUBLISH.resolve()), 'Linked publish child'
 if p.is_file():assert p.relative_to(PUBLISH).as_posix() in previous.get('runtime_files',{}), 'Unowned publish file: '+str(p)
PUBLISH.mkdir(parents=True,exist_ok=True)
for source,name in runtime:
 target=PUBLISH/name;target.parent.mkdir(parents=True,exist_ok=True)
 shutil.copy2(source,target)
for name in previous.get('runtime_files',{}):
 if name not in manifest['runtime_files']:
  retired=PUBLISH/name
  assert retired.resolve().is_relative_to(PUBLISH.resolve())
  if retired.is_file():retired.unlink()
actual={p.relative_to(PUBLISH).as_posix():digest(p) for p in PUBLISH.rglob('*') if p.is_file()}
assert actual==manifest['runtime_files'], 'Publish contents do not match runtime package'
PUBLISH_MANIFEST.write_text(json.dumps({'source':str(SOURCE_MOD),'directory':str(PUBLISH),
 'version':VERSION,'runtime_files':actual,'packages':manifest['packages']},ensure_ascii=False,indent=2),encoding='utf-8')
for src,dst in [('preview.png','kanami-preview.png'),('description.txt','kanami-description.txt'),
                ('description-uploader.txt','kanami-description-uploader.txt'),
                ('patch-notes.txt','kanami-patch-notes.txt'),('填写说明.md','kanami-upload-guide.md')]:
 shutil.copy2(ROOT/RELEASE_REL/src,PUBLISH.parent/dst)
manifest['publish_directory']=str(PUBLISH)
(OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(manifest['packages'],ensure_ascii=False,indent=2))
print('Verified stable upload directory: '+str(PUBLISH))
