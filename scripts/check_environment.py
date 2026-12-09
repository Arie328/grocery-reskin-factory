"""Read-only workstation preflight. Does not install, log in, build, or contact services."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys

POINTER = b'version https://git-lfs.github.com/spec/v1'


def probe(name, args):
    executable = shutil.which(name)
    result = {'available': bool(executable), 'path': executable, 'version': None}
    if not executable:
        return result
    if name in {'firebase', 'dotnet'}:
        result['versionStatus'] = 'not-probed-optional-tool'
        return result
    # Do not invoke .cmd wrappers through a string-built shell command on Windows.
    if Path(executable).suffix.lower() in {'.cmd', '.bat', '.ps1'}:
        result['versionStatus'] = 'not-probed-wrapper'
        return result
    try:
        p = subprocess.run([executable, *args], capture_output=True, timeout=12)
        match = re.search(r'\b(?:v)?\d+\.\d+(?:\.\d+)?(?:[a-z]\d+)?', p.stdout.decode('utf-8', 'replace'))
        result['version'] = match[0] if match else None
        result['exitCode'] = p.returncode
    except (OSError, subprocess.TimeoutExpired):
        result['versionStatus'] = 'probe-failed-or-timeout'
    return result


def pointer(path):
    if not path.is_file() or path.is_symlink():
        return False
    with path.open('rb') as stream:
        return stream.read(len(POINTER)) == POINTER


def inspect(project=None, unity_editor=None, backend=False):
    tools = {name: probe(name, args) for name, args in [
        ('git', ['--version']), ('node', ['--version']), ('npm', ['--version']),
        ('firebase', ['--version']), ('gh', ['--version']), ('dotnet', ['--version'])]}
    tools['python'] = {'available': True, 'path': sys.executable, 'version': platform.python_version()}
    tools['gitLfs'] = {'available': False}
    if tools['git']['available']:
        p = subprocess.run([tools['git']['path'], 'lfs', 'version'], capture_output=True, timeout=15)
        tools['gitLfs']['available'] = p.returncode == 0
        match = re.search(rb'git-lfs/(\d+\.\d+\.\d+)', p.stdout)
        tools['gitLfs']['version'] = match[1].decode() if match else None

    info = {'path': None, 'unityProjectFound': False, 'requiredUnity': None,
            'gitCommit': None, 'lfsPointerCount': None, 'localPackages': [], 'backendNodeMajor': None}
    blockers, warnings = [], []
    if not tools['git']['available']:
        blockers.append('Install Git for source and Git package dependencies.')
    if not tools['gitLfs']['available']:
        blockers.append('Install/enable Git LFS before restoring game assets.')
    if sys.version_info < (3, 10):
        blockers.append('Use Python 3.10 or newer for this supported setup.')
    if project:
        project = Path(project).resolve()
        info['path'] = str(project)
        version_file = project/'ProjectSettings/ProjectVersion.txt'
        manifest = project/'Packages/manifest.json'
        info['unityProjectFound'] = version_file.is_file() and manifest.is_file() and (project/'Assets').is_dir()
        if not info['unityProjectFound']:
            blockers.append('Specified directory is not a complete Unity project.')
        else:
            match = re.search(r'^m_EditorVersion:\s*(\S+)', version_file.read_text(encoding='utf-8-sig'), re.M)
            info['requiredUnity'] = match[1] if match else None
            deps = json.loads(manifest.read_text(encoding='utf-8-sig')).get('dependencies', {})
            for name, spec in deps.items():
                if not isinstance(spec, str) or not spec.startswith('file:'):
                    continue
                target = (project/'Packages'/spec[5:]).resolve()
                state = 'missing' if not target.exists() else ('lfs-pointer' if target.is_file() and pointer(target) else 'present-not-import-verified')
                info['localPackages'].append({'package': name, 'status': state})
                if state in {'missing', 'lfs-pointer'}:
                    blockers.append('Restore local Unity package: '+name)
            package = project/'Backend/Firebase/functions/package.json'
            if package.is_file():
                info['backendNodeMajor'] = json.loads(package.read_text(encoding='utf-8-sig')).get('engines', {}).get('node')
            if tools['git']['available']:
                base = [tools['git']['path'], '-C', str(project)]
                p = subprocess.run([*base, 'rev-parse', 'HEAD'], capture_output=True, timeout=15)
                if p.returncode == 0:
                    oid = p.stdout.decode().strip()
                    info['gitCommit'] = oid if re.fullmatch(r'[0-9a-f]{40,64}', oid) else None
                    files = subprocess.run([*base, 'ls-files', '-z'], capture_output=True, timeout=20)
                    if files.returncode == 0:
                        count = 0
                        for raw in files.stdout.split(b'\0'):
                            if not raw:
                                continue
                            candidate = project/os.fsdecode(raw)
                            if candidate.is_symlink() or not candidate.is_file():
                                continue
                            resolved = candidate.resolve()
                            if project not in resolved.parents:
                                continue
                            if resolved.stat().st_size <= 2048 and pointer(resolved):
                                count += 1
                        info['lfsPointerCount'] = count
                        if count:
                            blockers.append('Tracked files still contain Git LFS pointers; restore real assets.')
                    else:
                        warnings.append('Could not enumerate tracked files; LFS completeness is not verified.')
                else:
                    warnings.append('No readable Git HEAD; archive copies lack commit/complete LFS verification.')
    else:
        warnings.append('No project supplied; Unity version, packages and asset completeness are not verified.')

    editor = {'path': None, 'executablePresent': False, 'folderVersionMatchesProject': None,
              'versionEvidence': 'Hub folder name only; verify actual Editor version in Hub/Editor.',
              'androidBuildSupport': False, 'sdk': False, 'ndk': False, 'openJdk': False}
    if unity_editor:
        exe = Path(unity_editor).resolve()
        editor['path'] = str(exe)
        editor['executablePresent'] = exe.is_file()
        # Check only the normal Unity Hub install folder convention; no Editor launch/license effects.
        folder_version = exe.parent.parent.name
        if info['requiredUnity'] and re.fullmatch(r'\d+\.\d+\.\d+[abfp]\d+', folder_version):
            editor['folderVersionMatchesProject'] = folder_version == info['requiredUnity']
            if not editor['folderVersionMatchesProject']:
                blockers.append('Editor folder version differs from ProjectVersion.txt; do not auto-upgrade.')
        else:
            warnings.append('Editor version needs manual verification; folder convention is not conclusive.')
        android = exe.parent/'Data/PlaybackEngines/AndroidPlayer'
        editor.update({'androidBuildSupport': android.is_dir(), 'sdk': (android/'SDK').is_dir(),
                       'ndk': (android/'NDK/source.properties').is_file(), 'openJdk': (android/'OpenJDK/bin/java.exe').is_file()})
        if not editor['executablePresent'] or not all(editor[k] for k in ['androidBuildSupport', 'sdk', 'ndk', 'openJdk']):
            blockers.append('Install the matching Editor and Android Build Support with SDK/NDK/OpenJDK.')
    else:
        warnings.append('No Editor path supplied; install/modules not verified.')
    if backend:
        required = info['backendNodeMajor'] or '22'
        node = tools['node']['version'] or ''
        if not re.match(r'^v?'+re.escape(str(required))+r'\.', node):
            blockers.append('Backend task requires project-pinned Node.js major '+str(required)+'.')
        if not tools['npm']['available']:
            blockers.append('Backend task requires npm.')
        if not tools['firebase']['available']:
            warnings.append('Firebase CLI absent; needed for emulator/deployment, not plain node tests.')
    return {'schemaVersion': 1, 'status': 'blockers-found' if blockers else 'inventory-only-not-runtime-pass',
            'platform': platform.system(), 'tools': tools, 'project': info, 'unity': editor,
            'blockers': blockers, 'warnings': warnings,
            'notVerified': ['Unity license/account access', 'Codex/AI generation entitlements', 'SDK import/compile',
                            'Editor complete gameplay', 'Android build', 'device/ads/login/save', 'store/backend live state'],
            'sideEffects': 'No install/login/network/build/project writes; report file only when --out is provided.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project')
    parser.add_argument('--unity-editor', help='Full path to Unity.exe; Windows is the documented baseline.')
    parser.add_argument('--backend', action='store_true')
    parser.add_argument('--out', help='New report path; existing files are preserved.')
    args = parser.parse_args()
    try:
        if args.out and Path(args.out).exists():
            raise ValueError('Report already exists; use a new output path.')
        result = inspect(args.project, args.unity_editor, args.backend)
        text = json.dumps(result, ensure_ascii=False, indent=2)
        if args.out:
            target = Path(args.out).resolve()
            if args.project and (target == Path(args.project).resolve() or Path(args.project).resolve() in target.parents):
                raise ValueError('Place report outside the game project to preserve its working tree.')
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('x', encoding='utf-8') as stream:
                stream.write(text+'\n')
        print(text)
        sys.exit(1 if result['blockers'] else 0)
    except (ValueError, OSError, subprocess.TimeoutExpired) as error:
        print('CHECK FAILED: '+type(error).__name__+'; inspect paths/permissions without exposing credentials.', file=sys.stderr)
        sys.exit(2)
