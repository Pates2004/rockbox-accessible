"""Build the experimental RG35XX H application and a PortMaster install ZIP.

Run with Linux/WSL. Inputs, logs and intermediate files stay in the central
Workspace; a new release is published only after source, ELF and package checks.
See docs/ESPEAK-RG35XXH.md for requirements and hardware limitations.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import struct
import subprocess
import sys
import zipfile

from project_materials import project_materials_root, confined_path
from prepare_rg35xxh_toolchain import prepare
from build_espeak_clipplus import (release_source_files, source_modes, runtime_files,
                                  write_source_archive, verify_source_archive, DEFAULT_CONFIG)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'lib/espeak'))
from data_provenance import validate_supplied_data, validate_packaged_data, supplied_source

VERSION = 'mespeak-r49-rg35xxh-alpha6-20261225'
DEFAULTS = DEFAULT_CONFIG.replace(b'accessibility shortcut touch: on\n', b'')
digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()


def frozen_sources(engine):
    files, modes = {}, {}
    for label, repository in (('rockbox', ROOT), ('espeak-1.44.05-source', engine)):
        selected = release_source_files(repository, label)
        if label != 'rockbox':
            selected.update({'espeak-data/'+name: path for name, path in runtime_files(engine).items()})
        files.update({label+'/'+name: path for name, path in selected.items()})
        modes.update({label+'/'+name: mode for name, mode in source_modes(repository).items()})
    return files, {name: digest(path) for name, path in files.items()}, modes


def run(argv, directory, environment, log, timeout=5400):
    """Retain real exit status; terminate only this invocation's process group."""
    record = dict(argv=[str(x) for x in argv], directory=str(directory), timeout=timeout,
                  started=datetime.now(timezone.utc).isoformat())
    with log.open('x') as out:
        child = subprocess.Popen(argv, cwd=directory, env=environment, stdout=out,
                                 stderr=subprocess.STDOUT, start_new_session=True)
        record['pid'] = record['pgid'] = child.pid
        try:
            record['exit'] = child.wait(timeout=timeout)
        except BaseException as error:
            record['interruption'] = repr(error)
            os.killpg(child.pid, signal.SIGTERM)
            try: record['exit'] = child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                record['exit'] = child.wait(timeout=10)
            raise
        finally:
            record['finished'] = datetime.now(timezone.utc).isoformat()
            log.with_suffix('.json').write_text(json.dumps(record, indent=2)+'\n')
    if record['exit']:
        raise RuntimeError(f"Command failed with exit {record['exit']}; see {log}")


def elf64(image):
    if len(image) < 64 or image[:6] != b'\x7fELF\x02\x01':
        raise ValueError('Expected ELF64 little-endian image')
    kind, machine = struct.unpack_from('<HH', image, 16)
    if machine != 183 or kind not in (2, 3): raise ValueError('Expected AArch64 application/shared object')
    offset = struct.unpack_from('<Q', image, 40)[0]
    size, count = struct.unpack_from('<HH', image, 58)
    if size != 64 or not count or offset+size*count > len(image): raise ValueError('Invalid ELF section table')
    sections = [struct.unpack_from('<IIQQQQIIQQ', image, offset+i*size) for i in range(count)]
    for section in sections:
        if section[1] != 8 and section[4]+section[5] > len(image): raise ValueError('Truncated ELF section')
    return sections


def module_identity(image, suffix):
    sections = elf64(image)
    for table in sections:
        if table[1] not in (2, 11): continue
        if table[9] != 24 or table[5] % 24 or table[6] >= len(sections): raise ValueError('Invalid ELF symbols')
        strings = sections[table[6]]
        names = image[strings[4]:strings[4]+strings[5]]
        for offset in range(table[4], table[4]+table[5], 24):
            name, info, other, index, value, length = struct.unpack_from('<IBBHQQ', image, offset)
            if name >= len(names) or b'\0' not in names[name:]: raise ValueError('Invalid ELF symbol name')
            if names[name:names.index(b'\0', name)] != b'__header': continue
            if not index or index >= len(sections): raise ValueError('Invalid module header section')
            section = sections[index]
            relative = value-section[3]
            # lc_header.magic is unsigned long: eight bytes on AArch64 Linux
            # (LP64), unlike the Windows PE simulator's four-byte long (LLP64).
            if section[1] == 8 or relative < 0 or relative+12 > section[5]: raise ValueError('Invalid module header range')
            header = struct.unpack_from('<QHH', image, section[4]+relative)
            magic, target, api = header
            expected_api = {'.rock': 0xe008, '.codec': 50, '.ovl': 1}[suffix]
            expected_magic = (0x52434f44, 0x52454e43) if suffix == '.codec' else (0x526f634b,)
            if magic not in expected_magic or target != 126 or api != expected_api:
                raise ValueError(f'Wrong module target/ABI: {header}')
            return header
    raise ValueError('Module header symbol is missing')


def validate_application(build, toolchain, version):
    fields = dict(line.split(': ', 1) for line in (build/'rockbox-info.txt').read_text().splitlines() if ': ' in line)
    for key, expected in {'Target': 'rg35xxh', 'Target id': '126', 'Binary': 'rockbox', 'Version': version}.items():
        if fields.get(key) != expected: raise ValueError('Build identity mismatch: '+key)
    configuration = (build/'autoconf.h').read_text()
    for macro in ('HAVE_ESPEAK',):
        if not re.search(r'^#define '+macro+r'\b', configuration, re.M): raise ValueError('Missing '+macro)
    makefile=(build/'Makefile').read_text()
    for key,value in {'MODELNAME':'rg35xxh','TARGET_ID':'126','TARGET':'-DRG35XXH','APPLICATION':'yes','APP_TYPE':'sdl-app'}.items():
        if not re.search(r'^export '+key+r'\s*=\s*'+re.escape(value)+r'\s*$',makefile,re.M):raise ValueError('Wrong application configuration: '+key)
    if re.search(r'^#define (SIMULATOR|BOOTLOADER|HAVE_TOUCHSCREEN)\b', configuration, re.M):
        raise ValueError('Unexpected simulator/bootloader/touch configuration')
    application = build/'rockbox'
    elf64(application.read_bytes())
    unstripped = build/'rockbox.elf'
    elf64(unstripped.read_bytes())
    symbols = subprocess.check_output([toolchain['prefix']+'nm', '--defined-only', str(unstripped)], env=toolchain['environment'], text=True)
    for symbol in ('rb_espeak_synth', 'tts_speak', 'rg35xxh_platform_menu'):
        if not re.search(r'\b'+symbol+r'$', symbols, re.M): raise ValueError('Missing speech/platform symbol: '+symbol)
    attributes = subprocess.check_output([toolchain['prefix']+'readelf', '-l', '-d', '-V', str(application)], env=toolchain['environment'], text=True)
    if '/lib/ld-linux-aarch64.so.1' not in attributes: raise ValueError('Wrong ELF interpreter')
    versions = {tuple(map(int, x.split('.'))) for x in re.findall(r'GLIBC_(\d+(?:\.\d+)+)', attributes)}
    if any(v > (2, 28) for v in versions): raise ValueError('Application exceeds the glibc2.28 baseline')
    proof = build/'validated-rockbox-stripped'
    print('Creating retained ELF stripping proof for artifact validation:', proof, flush=True)
    subprocess.run([toolchain['prefix']+'objcopy', '-S', '-x', str(unstripped), str(proof)],env=toolchain['environment'],check=True)
    if proof.read_bytes()!=application.read_bytes():raise ValueError('Application differs from the validated ELF')
    (build/'validated-elf.txt').write_text(attributes+'\n'+symbols)
    return dict(sha256=digest(application),unstripped_sha256=digest(unstripped),
                glibc_versions=sorted('.'.join(map(str,v)) for v in versions))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--espeak-source', type=Path, default=supplied_source())
    parser.add_argument('--allow-experimental-espeak', action='store_true')
    parser.add_argument('--jobs', type=int, default=min(4, os.cpu_count() or 2))
    parser.add_argument('--version', default=VERSION)
    parser.add_argument('--build-directory', type=Path,
                        help='Reuse this target build inside the central Workspace; packaging remains fresh')
    args = parser.parse_args()
    if not args.allow_experimental_espeak:
        parser.error('Add --allow-experimental-espeak: physical console tests are still required; report results in an issue or pull request')
    if args.jobs < 1 or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,79}', args.version): parser.error('Invalid jobs/version')
    dirty = subprocess.check_output(['git', '-C', str(ROOT), 'status', '--porcelain'], text=True)
    if dirty: raise RuntimeError('Commit source changes before creating a source-bound application release')
    engine = args.espeak_source.resolve()
    provenance = validate_supplied_data(engine)
    files, expected, modes = frozen_sources(engine)
    sdk = prepare()
    workspace = project_materials_root(ROOT, 'Workspace')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run_directory = confined_path(workspace/('rg35xxh-build-'+stamp), workspace)
    run_directory.mkdir(parents=True, exist_ok=False)
    build = run_directory
    if args.build_directory:
        build = confined_path(args.build_directory, workspace).resolve(strict=True)
        # Reconfigure before Make, but refuse to reuse a different project or
        # target. The SDK and all final ELF/source/package checks still run.
        makefile = (build/'Makefile').read_text()
        for expected_line in ('export ROOTDIR='+str(ROOT), 'export MODELNAME=rg35xxh',
                              'export TARGET_ID=126', 'export ESPEAK=1'):
            if expected_line not in makefile.splitlines():
                raise ValueError('Incompatible incremental build: '+expected_line)
    environment = dict(sdk['environment'], VERSION=args.version, OMP_NUM_THREADS=str(args.jobs))
    run(['bash', str(ROOT/'tools/configure'), '--target=rg35xxh', '--type=n', '--sdl-threads',
         '--integrated-espeak', '--allow-experimental-espeak', '--compiler-prefix='+sdk['prefix']], build, environment, run_directory/'configure.log', 240)
    run(['make', '-j'+str(args.jobs)], build, environment, run_directory/'build.log')
    identity = validate_application(build, sdk, args.version)
    stage = run_directory/'install'; stage.mkdir()
    run(['make', 'fullinstall', 'RBPREFIX='+str(stage)], build, environment, run_directory/'install.log', 900)
    package = run_directory/'package'; package.mkdir()
    app = package/'rockbox-accessible'; app.mkdir()
    runtime = app/'.rockbox'; runtime.mkdir()
    shutil.move(str(stage/'bin/rockbox'), app/'rockbox')
    for source in (stage/'share/rockbox', stage/'lib/rockbox'):
        if not source.is_dir(): raise ValueError('Missing installed application data: '+str(source))
        for item in source.iterdir():
            if (runtime/item.name).exists(): raise ValueError('Colliding installed resources: '+item.name)
            shutil.move(str(item), runtime/item.name)
    shutil.copytree(engine/'espeak-data', runtime/'espeak-data')
    for catalog in (build/'apps/lang').glob('*.vstrings'): shutil.copy2(catalog, runtime/'langs'/catalog.name)
    (runtime/'config.cfg').write_bytes(DEFAULTS)
    shutil.copy2(ROOT/'docs/profiles/Accessible-Polish-RG35XXH.cfg', app/'Accessible-Polish.cfg')
    shutil.copy2(ROOT/'tools/run-espeak-rg35xxh.sh', package/'Rockbox Accessible.sh')
    (package/'Rockbox Accessible.sh').chmod(0o755)
    for name in ('ESPEAK-RG35XXH.md','ESPEAK-RG35XXH-PL.md','ACCESSIBILITY-BUTTONS.md','ACCESSIBILITY-BUTTONS-PL.md'):
        shutil.copy2(ROOT/'docs'/name, app/name)
    for name, source in [('Rockbox-COPYING.txt', ROOT/'docs/COPYING'), ('eSpeak-LICENSE.txt',ROOT/'lib/espeak/License.txt'),
                         ('Sonic-LICENSE.txt',ROOT/'lib/espeak/sonic/LICENSE')]: shutil.copy2(source,app/name)
    notices=app/'toolchain-notices';notices.mkdir()
    for group in ('compiler','sdl'):
        for copyright_file in Path(sdk[group]).glob('usr/share/doc/*/copyright'):
            shutil.copy2(copyright_file,notices/(group+'-'+copyright_file.parent.name+'-copyright.txt'))
    modules={}
    for path in runtime.rglob('*'):
        if path.suffix in ('.rock','.codec','.ovl'):
            modules[path.relative_to(app).as_posix()]=module_identity(path.read_bytes(),path.suffix)
    if not modules: raise ValueError('No loadable modules were installed')
    data={path.relative_to(runtime/'espeak-data').as_posix():digest(path) for path in (runtime/'espeak-data').rglob('*') if path.is_file()}
    validate_packaged_data(provenance,data)
    if {name:digest(path) for name,path in files.items()} != expected or validate_supplied_data(engine)!=provenance:
        raise ValueError('Sources/data changed during compilation')
    manifest=dict(target='rg35xxh',version=args.version,kind='Experimental AArch64 hosted application; not firmware',
                  rockbox_revision=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip(),
                  espeak_data_provenance=provenance,toolchain_lock_sha256=sdk['lock_sha256'],elf=identity,
                  default_profile='standard-en',accessibility_shortcut='triple Select; physical Power remains owned by the OS',
                  modules=modules,files={path.relative_to(package).as_posix():digest(path) for path in package.rglob('*') if path.is_file()})
    (app/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n')
    pending=run_directory/'release';pending.mkdir()
    archive_path=pending/('rockbox-'+args.version+'-portmaster.zip')
    with zipfile.ZipFile(archive_path,'x',zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(package.rglob('*')):
            if path.is_file():archive.write(path,path.relative_to(package).as_posix())
    with zipfile.ZipFile(archive_path) as archive:
        if archive.testzip():raise ValueError('Corrupt install ZIP')
        for name,value in manifest['files'].items():
            if hashlib.sha256(archive.read(name)).hexdigest()!=value:raise ValueError('Package byte mismatch: '+name)
    source_archive=pending/('rockbox-'+args.version+'-source.tar.gz')
    write_source_archive(source_archive,files,expected,modes,{'target':'rg35xxh','version':args.version,'rockbox_revision':manifest['rockbox_revision']})
    verify_source_archive(source_archive,expected)
    release=project_materials_root(ROOT,'installfiles')/'rg35xxh'
    if release.exists():raise RuntimeError('Preserve/review the existing RG35XXH release before replacement')
    shutil.move(str(pending),release)
    print('Application package ready for validation:',release,flush=True)


if __name__=='__main__':main()
