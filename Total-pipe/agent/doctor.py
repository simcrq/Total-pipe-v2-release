"""Report prerequisites and separate candidate capability from native final readiness."""
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

from . import ROOT, COMPONENT
from .adapters import redact
from .requests import SOURCE_KINDS, resolve_page_mode


def probe(argv, cwd=ROOT, timeout=20):
    try:
        result = subprocess.run([str(a) for a in argv], cwd=cwd, capture_output=True, text=True,
                                encoding='utf-8', errors='replace', timeout=timeout,
                                env={**os.environ, 'OFFICECLI_NO_AUTO_RESIDENT': '1'})
        return result.returncode == 0, redact(result.stdout.strip() or result.stderr.strip())
    except (OSError, subprocess.SubprocessError) as error:
        return False, str(error)


def doctor(deep=False, source_kind=None, page_mode=None):
    if source_kind is not None and source_kind not in SOURCE_KINDS:
        raise ValueError('Unsupported source_kind')
    page_mode = resolve_page_mode(page_mode, source_kind)
    topic = source_kind in ('topic', 'pptx')
    checks = []
    def add(key, ok, detail, remedy, optional=False, skipped=False):
        checks.append({'id': key, 'status': 'SKIP' if skipped else 'PASS' if ok else 'WARNING' if optional else 'FAIL',
                       'detail': detail, 'remedy': '' if ok else remedy})
        return bool(ok)
    py = add('python.version', sys.version_info >= (3, 12), sys.version.split()[0], 'Use Python 3.12 or newer.')
    ok, detail = probe([sys.executable, '-c', 'import deck_compiler; from PIL import Image; import lxml, pdfplumber'], COMPONENT)
    compiler = add('python.import.deck_compiler', ok, detail or str(COMPONENT), 'Install Total-pipe requirements with this Python and use the Total-pipe cwd.')
    scene = page_mode == 'page_scene'
    ok, detail = probe([sys.executable, '-c', 'import pptx; print(pptx.__version__)'], COMPONENT)
    scene_pptx = add('python.import.python_pptx', ok, detail or 'Not installed', 'Install python-pptx>=1.0 from Total-pipe/requirements.txt.',
                     optional=not scene)
    if topic:
        for key in ('node.version', 'node.rpa_cli', 'mineru.auth', 'paperworkflow.bridge', 'paperworkflow.runtime_imports'):
            add(key, False, 'Topic jobs do not require PaperWorkflow or RPA.', '', skipped=True)
        if scene:
            for key in ('officecli.present', 'officecli.version', 'officecli.runtime'):
                add(key, False, 'Topic jobs build with PageScene.', '', skipped=True)
            present = version = runtime = False
        else:
            office = shutil.which('officecli')
            present = add('officecli.present', bool(office), office or 'Not found',
                          'Install OfficeCLI >=1.0.152 and add it to PATH.')
            ok, detail = probe([office or 'officecli', '--version'])
            match = re.search(r'(\d+)\.(\d+)\.(\d+)', detail)
            version = add('officecli.version', ok and bool(match) and tuple(map(int, match.groups())) >= (1, 0, 152), detail,
                          'Install OfficeCLI >=1.0.152.')
            runtime = True
            add('officecli.runtime', False, 'Run doctor --deep to write and close a temporary PPTX.',
                'Run deep diagnostics.', optional=True, skipped=True)
        node = rpa = False
        auth = verified = bridge = evidence_ready = markdown_ready = pdf_ready = False
    else:
        ok, detail = probe(['node', '--version'])
        match = re.search(r'v?(\d+)\.', detail)
        node = add('node.version', ok and bool(match) and int(match.group(1)) >= 22, detail, 'Install Node.js >=22 and add it to PATH.')
        ok, detail = probe(['node', ROOT/'research-ppt-assistant/server/cli.mjs', '--help'])
        rpa = add('node.rpa_cli', ok, detail[:120], 'Restore the RPA CLI and use a supported Node.js runtime.')
        office = shutil.which('officecli')
        present = add('officecli.present', bool(office), office or 'Not found',
                      'Install OfficeCLI >=1.0.152 and add it to PATH.', optional=scene)
        ok, detail = probe([office or 'officecli', '--version'])
        match = re.search(r'(\d+)\.(\d+)\.(\d+)', detail)
        version = add('officecli.version', ok and bool(match) and tuple(map(int, match.groups())) >= (1, 0, 152), detail,
                      'Install OfficeCLI >=1.0.152.', optional=scene)
        runtime = True
        if deep and present and version:
            with tempfile.TemporaryDirectory(prefix='totalpipe-doctor-') as temporary:
                path = Path(temporary)/'probe.pptx'
                runtime, detail = probe([office, 'create', path, '--json'])
                if runtime:
                    runtime, detail = probe([office, 'close', path, '--json'])
                runtime = runtime and path.is_file() and path.stat().st_size > 0
                if runtime:
                    runtime, detail = probe([office, 'validate', path, '--json'])
                    try:
                        from deck_compiler.officecli import schema_error_count
                        runtime = runtime and schema_error_count(json.loads(detail)) == 0
                        with zipfile.ZipFile(path) as package:
                            runtime = runtime and 'ppt/presentation.xml' in package.namelist()
                    except (ValueError, zipfile.BadZipFile):
                        runtime = False
                add('officecli.runtime', runtime, detail, 'Inspect OfficeCLI permissions and its runtime installation.', optional=scene)
        else:
            add('officecli.runtime', False, 'Run doctor --deep to write and close a temporary PPTX.', 'Run deep diagnostics.', optional=True, skipped=True)
        auth = verified = False
        auth_skipped = source_kind in ('markdown', 'workflow', 'deck_ir') and not deep
        auth_status = 'skipped'
        if not auth_skipped:
            ok, detail = probe([sys.executable, COMPONENT/'agent/bridges/paperworkflow_bridge.py', '--op', 'mineru_auth'])
            try:
                response = json.loads(detail)
                result = response['result'] if ok and response.get('ok') else {}
                auth, verified = result.get('ready') is True, result.get('verified') is True
                auth_status = result.get('status', 'unavailable')
            except (ValueError, KeyError, TypeError):
                auth_status = 'unavailable'
        descriptions = {'verified': 'Official MinerU CLI auth --verify succeeded (environment, PWF config or cached CLI login); no document uploaded.',
                        'not_required': 'Configured flash extraction does not require authentication.',
                        'missing_cli': 'Configured MinerU CLI not found.',
                        'invalid': 'Official MinerU CLI rejected or could not find its credentials.',
                        'unavailable': 'MinerU credential verification could not complete; check CLI/network or retry.',
                        'skipped': 'OCR authentication not needed for this input; use source_kind=pdf or deep to verify.'}
        add('mineru.auth', auth, descriptions.get(auth_status, descriptions['unavailable']),
            'Run the configured mineru-open-api auth --verify; authenticate with mineru-open-api auth if needed. Keep credentials outside job files.',
            optional=source_kind != 'pdf', skipped=auth_skipped)
        ok, detail = probe([sys.executable, COMPONENT/'agent/bridges/paperworkflow_bridge.py', '--op', 'version'])
        try:
            bridge = ok and json.loads(detail)['ok']
        except (ValueError, KeyError):
            bridge = False
        required_evidence = source_kind in (None, 'markdown', 'pdf')
        add('paperworkflow.bridge', bridge, detail[:200], 'Restore PaperWorkflow beside Total-pipe and install its dependencies.',
            optional=not required_evidence)
        kind = 'pdf' if source_kind == 'pdf' else 'markdown'
        ok, detail = probe([sys.executable, COMPONENT/'agent/bridges/paperworkflow_bridge.py',
                            '--op', 'dependencies', '--source-kind', kind])
        imports = {}
        try:
            response = json.loads(detail)
            if ok and response.get('ok'):
                imports = response['result']
        except (ValueError, KeyError, TypeError):
            pass
        markdown_ready = imports.get('markdown_ready') is True
        pdf_ready = imports.get('pdf_ready') is True
        evidence_ready = pdf_ready if kind == 'pdf' else markdown_ready
        missing = [check.get('error', check.get('module')) for check in imports.get('checks', []) if not check.get('ok')]
        add('paperworkflow.runtime_imports', evidence_ready,
            '; '.join(missing) if missing else f'{kind} evidence imports loaded; no OCR or upload was run.' if evidence_ready else detail[:200],
            'Install PaperWorkflow dependencies into this same Python interpreter (including loguru, requests and pyyaml for PDF ingestion).',
            optional=not required_evidence)
    try:
        from deck_compiler.fonts import resolve_theme_fonts, missing_glyphs
        font, _, _ = resolve_theme_fonts({'font_family': 'Noto Sans CJK SC', 'font_file': 'NotoSansCJK-Regular.ttc'}, ROOT, '中文科研')
        cjk = not missing_glyphs(font, '中文科研')
        detail = str(font)
    except (OSError, ValueError, ImportError) as error:
        cjk, detail = False, str(error)
    add('fonts.cjk', cjk, detail, 'Install compiler dependencies and a Chinese font, or set TOTALPIPE_FONT_DIR.', optional=True)
    pdf = importlib.util.find_spec('pdfplumber') is not None
    add('pdfplumber', pdf, 'Available' if pdf else 'Not installed', 'Install pdfplumber>=0.11.', optional=True)
    powerpoint = (sys.platform == 'darwin' and any(p.is_dir() for p in
        [Path('/Applications/Microsoft PowerPoint.app'), Path.home()/'Applications/Microsoft PowerPoint.app']))
    if sys.platform == 'win32':
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r'PowerPoint.Application\CLSID'):
                powerpoint = True
        except OSError:
            pass
    add('powerpoint.native', powerpoint, 'Application detected; UI/export acceptance still required.' if powerpoint else
        'Native PowerPoint not detected.', 'Use Windows/macOS with Microsoft PowerPoint for formal final validation.', optional=True)
    preview = importlib.util.find_spec('pypdfium2') is not None
    add('powerpoint.preview', pdf and preview, 'PowerPoint PDF page preview dependencies available.' if pdf and preview else
        'PDF page preview dependency missing.', 'Install the declared pdfplumber dependencies, including pypdfium2.', optional=True)
    needs = {'build'}
    if source_kind not in ('deck_ir', 'topic', 'pptx'):
        needs.add('rpa')
        if source_kind != 'workflow':
            needs.add('evidence')
    build_ready = py and compiler and (scene_pptx if scene else (present and version and runtime))
    capabilities = {'can_evidence_markdown': py and bridge and markdown_ready,
        'can_evidence_pdf': py and bridge and pdf_ready and auth,
        'can_rpa': py and node and rpa, 'can_build_editable': build_ready,
        'can_native_final': py and compiler and powerpoint and pdf,
        'can_native_preview': pdf and preview,
        'native_acceptance_operations': ['render', 'review', 'ingest'],
        'runtime_verified': bool(deep and present and version and runtime),
        'authentication_verified': verified,
        'page_mode': page_mode,
        'blocked_stages': [name for name, ready in [('evidence', py and bridge and evidence_ready and (source_kind != 'pdf' or auth)),
                           ('rpa', py and node and rpa), ('build', build_ready)] if name in needs and not ready]}
    return {'status': 'FAIL' if any(c['status'] == 'FAIL' for c in checks) else 'WARNING' if any(c['status'] == 'WARNING' for c in checks) else 'PASS',
            'checks': checks, **capabilities}
