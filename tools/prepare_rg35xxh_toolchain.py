"""Prepare a local, pinned PortMaster-compatible AArch64 GNU toolchain.

No package installation, apt configuration, privileged operation or system SDK
replacement is performed. Compiler and SDL2 link inputs stay in Workspace.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import shlex
import subprocess
import tarfile
import urllib.request
import uuid

from project_materials import project_materials_root, confined_path

ROOT=Path(__file__).resolve().parents[1]
LOCK=Path(__file__).with_name('rg35xxh-toolchain.json')
sha=lambda data:hashlib.sha256(data).hexdigest()


def archive_members(data):
    """Read a verified Debian ar container without executing maintainer scripts."""
    if data[:8]!=b'!<arch>\n':raise ValueError('Not a Debian ar archive')
    offset=8
    while offset<len(data):
        header=data[offset:offset+60]
        if len(header)!=60 or header[58:60]!=b'`\n':raise ValueError('Malformed Debian archive')
        name=header[:16].decode('ascii').strip().rstrip('/')
        length=int(header[48:58])
        start=offset+60
        if length<0 or start+length>len(data):raise ValueError('Truncated Debian archive')
        if name.startswith('data.tar'):
            with tarfile.open(fileobj=io.BytesIO(data[start:start+length]),mode='r:*') as archive:
                for member in archive:
                    relative=PurePosixPath(member.name)
                    if relative.is_absolute() or '..' in relative.parts:raise ValueError('Unsafe SDK member')
                    if member.isdir():continue
                    if member.isfile():yield relative.as_posix(),member.mode,archive.extractfile(member).read(),None
                    elif member.issym():yield relative.as_posix(),member.mode,None,member.linkname
                    else:raise ValueError('Unsupported SDK member type')
            return
        offset=start+length+(length&1)
    raise ValueError('Debian archive has no data payload')


def download(package, directory):
    directory.mkdir(parents=True,exist_ok=True)
    path=directory/Path(package['url']).name
    if path.exists():data=path.read_bytes()
    else:
        print('Downloading',package['name'],package['version'],flush=True)
        with urllib.request.urlopen(package['url'],timeout=120) as response:data=response.read()
        if len(data)!=package['size'] or sha(data)!=package['sha256']:raise ValueError('Downloaded SDK identity mismatch')
        with path.open('xb') as output:output.write(data)
    if len(data)!=package['size'] or sha(data)!=package['sha256']:raise ValueError('Cached SDK identity mismatch: '+str(path))
    return data


def prepare_group(group, cache):
    base=cache/group['directory']
    destination=base/group['subdirectory']
    # Check before extracting any payload: on ordinary NTFS these Linux names
    # would overwrite one another even though each archive hash is correct.
    packages=[(package,download(package,base/'downloads')) for package in group['packages']]
    names={}
    case_directories=set()
    for package,data in packages:
        for name,mode,content,link in archive_members(data):
            previous=names.setdefault(name.casefold(),name)
            if previous!=name:case_directories.add(Path(name).parent)
    for relative in sorted(case_directories):
        directory=destination/relative
        directory.mkdir(parents=True,exist_ok=True)
        if not directory.resolve().is_relative_to(destination.resolve()):raise ValueError('SDK case directory escapes destination')
        name='.rg35xxh-case-'+uuid.uuid4().hex+'a'
        probe=directory/name
        try:
            with probe.open('xb') as output:output.write(b'case sensitivity probe\n')
            sensitive=not (directory/name.upper()).exists()
        finally:
            probe.unlink()
        if not sensitive:
            raise RuntimeError('SDK needs a case-sensitive directory before extraction: '+str(directory)+
                               '. On Windows enable its per-directory case-sensitive flag; see docs/ESPEAK-RG35XXH.md')
    expected={}
    for package,data in packages:
        for name,mode,content,link in archive_members(data):
            record=dict(mode=mode,sha256=sha(content)) if content is not None else dict(link=link)
            expected[name]=record
            path=destination/name
            if not path.parent.resolve().is_relative_to(destination.resolve()):raise ValueError('SDK parent link escapes destination')
            if content is not None:
                if path.is_symlink():raise ValueError('Unexpected linked SDK file: '+str(path))
                if path.exists():
                    if sha(path.read_bytes())!=record['sha256']:raise ValueError('Existing SDK file differs: '+str(path))
                else:
                    path.parent.mkdir(parents=True,exist_ok=True)
                    with path.open('xb') as output:output.write(content)
                    path.chmod(mode)
            else:
                if Path(link).is_absolute() or not (path.parent/link).resolve().is_relative_to(destination.resolve()):
                    raise ValueError('SDK symbolic link escapes destination: '+name)
                if path.is_symlink():
                    if os.readlink(path)!=link:raise ValueError('Existing SDK link differs: '+name)
                elif path.exists():raise ValueError('Expected SDK symbolic link: '+name)
                else:
                    path.parent.mkdir(parents=True,exist_ok=True)
                    path.symlink_to(link)
    record=dict(lock_sha256=sha(LOCK.read_bytes()),files=expected,packages=group['packages'],
                role='Verified cross-build inputs; archives are required to validate extracted SDK bytes before builds',
                reassess_when='No current RG35XXH build, test or corresponding-source replay uses this SDK generation')
    metadata=base/'validated-sdk.json'
    encoded=json.dumps(record,indent=2,sort_keys=True)+'\n'
    if not metadata.exists():metadata.write_text(encoded,encoding='utf-8')
    elif metadata.read_text(encoding='utf-8')!=encoded:raise ValueError('SDK validation manifest changed')
    return destination


def write_exact(path, text):
    if path.exists():
        if path.read_text()!=text:raise ValueError('Existing compiler wrapper differs: '+str(path))
    else:path.write_text(text)
    path.chmod(0o755)


def prepare(cache=None):
    if os.name!='posix':raise RuntimeError('Run in Linux or WSL; see docs/ESPEAK-RG35XXH.md')
    workspace=project_materials_root(ROOT,'Workspace')
    cache=confined_path(cache or workspace/'toolchains',workspace)
    lock=json.loads(LOCK.read_text())
    if lock['format']!=1 or lock['target']!='aarch64-linux-gnu':raise ValueError('Unsupported SDK lock')
    compiler=prepare_group(lock['groups']['compiler'],cache)
    sdl=prepare_group(lock['groups']['sdl2'],cache)
    wrappers=compiler.parent/'bin'
    wrappers.mkdir(exist_ok=True)
    names={'gcc':'gcc-8','g++':'g++-8','cpp':'cpp-8','ld':'ld','gcc-ar':'gcc-ar-8',
           'gcc-ranlib':'gcc-ranlib-8','objcopy':'objcopy','as':'as','nm':'nm','readelf':'readelf'}
    for name,binary in names.items():
        actual=compiler/'usr/bin'/('aarch64-linux-gnu-'+binary)
        if not actual.resolve().is_relative_to(compiler.resolve()) or not actual.is_file():raise ValueError('Missing cross tool: '+str(actual))
        options=['--sysroot='+str(compiler)] if name in ('gcc','g++','cpp','ld') else []
        text='#!/bin/sh\nexport LD_LIBRARY_PATH='+shlex.quote(str(compiler/'usr/lib/x86_64-linux-gnu'))+'${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}\nexec '+shlex.join([str(actual),*options])+' "$@"\n'
        write_exact(wrappers/('rg35xxh-'+name),text)
    text='''#!/bin/sh
case "$1" in
 --version) echo 2.0.9 ;;
 --cflags) echo '-I'''+str(sdl)+'''/usr/include/SDL2 -I'''+str(sdl)+'''/usr/include/aarch64-linux-gnu -D_REENTRANT' ;;
 --libs) echo '-L'''+str(sdl)+'''/usr/lib/aarch64-linux-gnu -lSDL2 -Wl,--allow-shlib-undefined' ;;
 --static-libs) exit 1 ;;
 *) exit 1 ;;
esac
'''
    write_exact(wrappers/'sdl2-config',text)
    environment=dict(os.environ,PATH=str(wrappers)+os.pathsep+os.environ.get('PATH',''))
    machine=subprocess.check_output([str(wrappers/'rg35xxh-gcc'),'-dumpmachine'],env=environment,text=True).strip()
    version=subprocess.check_output([str(wrappers/'rg35xxh-gcc'),'-dumpfullversion'],env=environment,text=True).strip()
    if machine!='aarch64-linux-gnu' or version!='8.3.0':raise ValueError('Unexpected actual cross compiler')
    return dict(prefix=str(wrappers/'rg35xxh-'),environment=environment,compiler=str(compiler),
                sdl=str(sdl),lock_sha256=sha(LOCK.read_bytes()),version=version,machine=machine)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache',type=Path)
    arguments=parser.parse_args()
    result=prepare(arguments.cache)
    print('Verified local GNU AArch64 toolchain:',result['prefix'],flush=True)


if __name__=='__main__':main()
