import argparse
import ctypes
from ctypes import wintypes
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import struct
import subprocess
import sys
import time

from test_tts_simulator import find_window, send_key, shutdown, windows_backend
from test_accessibility_services_gui import PrivateDesktop, ServicesProbe, prepare_input_layout
from test_tts_recorder_gui import RecorderMemoryProbe


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from project_materials import project_materials_root as _project_materials_root, confined_path
from build_espeak_clipplus import diagnostic_card_state



ROOT = Path(__file__).resolve().parents[2]
TARGETS = {
    'sansaclipplus': {'target_id': 66, 'label': 'Clip+', 'release': 'simwindows', 'root_items': 10},
    'sansaclipzip': {'target_id': 68, 'label': 'Clip Zip', 'release': 'simwindows-clipzip', 'root_items': 10},
    'hibyr1': {'target_id': 124, 'label': 'HiBy R1', 'release': 'simwindows-hibyr1', 'root_items': 8},
    'rg35xxh': {'target_id': 126, 'label': 'RG35XX H', 'release': 'simwindows-rg35xxh', 'root_items': 8},
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(directory):
    return {path.relative_to(directory).as_posix(): digest(path)
            for path in directory.rglob('*') if path.is_file()}


class PackageInputProbe(ServicesProbe):
    """Use the qualified bounded/acknowledged input on the owned private window."""

    def __init__(self, process, executable, window, layout, report):
        self.native = PrivateDesktop()
        self.desktop = self.native.current()
        self.native.owns(process.pid, window, self.desktop)
        self.process, self.window = process, window
        self.started = time.perf_counter()
        self.report = report
        report.update(input_layout=layout, raw_input=[])
        self.memory = RecorderMemoryProbe(process, executable, layout,
                                          report.setdefault('input_memory', {}))

    def close(self):
        self.memory.close()


def validate_clean_profile(directory, manifest):
    if manifest.get('default_profile') not in (None, 'standard-en'):
        raise AssertionError('Unknown release default profile')
    files = inventory(directory)
    if set(files) != set(manifest['files']) | {'manifest.json'}:
        raise AssertionError('Package contains unmanifested files or is incomplete')
    disk = directory / 'simdisk'
    if {path.name for path in disk.iterdir()} != {'.rockbox'}:
        raise AssertionError('Package contains user files or a test disk marker')
    runtime_names = {'simulator.log', '.resume.cfg', '.resume.cfg.new', 'config.cfg.new',
                     'nvram.bin', 'playername.txt', '.tts-test-profile'}
    for path in directory.rglob('*'):
        name = path.name.lower()
        card_relative = path.relative_to(disk) if path.is_relative_to(disk) else None
        if ((card_relative is not None and diagnostic_card_state(card_relative)) or
                name in runtime_names or name in ('accessibility.cfg', 'accessibility-typing.cfg', 'accessibility-screen.cfg',
                                             'accessibility-shortcut.cfg', 'connectivity.cfg', 'accessibility-typing-echo.cfg',
                                             'accessibility-lock.cfg', 'touch-sensitivity.cfg', 'empty-feedback.cfg',
                                             'tts-reader.cfg', 'bluetooth.cfg') or
                name.startswith(('accessibility.cfg.', 'accessibility-typing.cfg.', 'accessibility-screen.cfg.',
                                 'accessibility-shortcut.cfg.', 'connectivity.cfg.', 'accessibility-typing-echo.cfg.',
                                 'accessibility-lock.cfg.', 'touch-sensitivity.cfg.', 'empty-feedback.cfg.',
                                 'tts-reader.cfg.', 'bluetooth.cfg.')) or path.suffix.lower() == '.gc' or
                name.endswith(('.bmark', '.bookmark')) or
                '.bmark.' in name or '.bookmark.' in name):
            raise AssertionError(f'Package contains saved runtime state: {path.name}')
    expected = {
        'lang': '/.rockbox/langs/polski.lng',
        'talk menu': 'on', 'talk dir': 'spell', 'talk file': 'spell',
        'talk dir clip': 'off', 'talk file clip': 'off',
        'tts enabled': 'on', 'tts language': 'system', 'tts variant': '',
        'tts rate': '175', 'tts rate scale': 'percent', 'tts punctuation': 'none',
        'tts ducking': 'on', 'tts ducking level': '25', 'tts pitch': '50',
        'tts volume': '100', 'tts range': '50', 'tts wordgap': '0', 'volume': '-25',
    }
    if manifest.get('default_profile') == 'standard-en':
        expected.update({
            'lang': '/.rockbox/langs/english.lng', 'talk menu': 'off', 'tts enabled': 'off',
            'accessibility shortcut enabled': 'on', 'accessibility shortcut tts': 'on',
            'accessibility shortcut voice files': 'off', 'accessibility shortcut touch': 'on',
            'accessibility shortcut curtain': 'off',
        })
        if manifest.get('target') == 'rg35xxh':
            expected.pop('accessibility shortcut touch')
    settings = {}
    for line in (disk / '.rockbox/config.cfg').read_text(encoding='utf-8').splitlines():
        key, separator, value = line.partition(':')
        key = key.strip()
        if not separator or key in settings:
            raise AssertionError('Invalid or duplicate setting in clean profile')
        settings[key] = value.strip()
    if settings != expected:
        raise AssertionError(f'Package does not contain clean default settings: {settings}')
    return settings


def module_header_offset(image):
    pe = struct.unpack_from('<I', image, 0x3c)[0]
    optional = pe + 24
    if struct.unpack_from('<H', image, optional)[0] != 0x20b:
        raise AssertionError('Expected a PE32+ module')
    section_count = struct.unpack_from('<H', image, pe + 6)[0]
    section_table = optional + struct.unpack_from('<H', image, pe + 20)[0]

    def file_offset(rva):
        for index in range(section_count):
            section = section_table + index * 40
            address, size, position = struct.unpack_from('<III', image, section + 12)
            if address <= rva < address + size:
                return position + rva - address
        raise AssertionError(f'Export RVA outside module sections: {rva}')

    exports = file_offset(struct.unpack_from('<I', image, optional + 112)[0])
    count, functions, names, ordinals = struct.unpack_from('<IIII', image, exports + 24)
    for index in range(count):
        name = file_offset(struct.unpack_from('<I', image, file_offset(names) + index * 4)[0])
        if image[name:image.index(b'\0', name)] != b'__header':
            continue
        ordinal = struct.unpack_from('<H', image, file_offset(ordinals) + index * 2)[0]
        header = file_offset(struct.unpack_from('<I', image, file_offset(functions) + ordinal * 4)[0])
        return header
    raise AssertionError('Rockbox module header export is missing')


def module_header(image):
    return struct.unpack_from('<IHH', image, module_header_offset(image))


def validate_manifest_target(manifest, target):
    if 'target' in manifest and manifest['target'] != target:
        raise AssertionError(f'Package target mismatch: expected {target}, found {manifest["target"]}')


def validate_module_identity(header, module, target, plugin_abi=0xe008):
    magic, target_id, version = header
    expected_api = {'.codec': 50, '.ovl': 1, '.rock': plugin_abi}[module.suffix]
    expected_magic = (0x52434f44, 0x52454e43) if module.suffix == '.codec' else (0x526f634b,)
    if target_id != TARGETS[target]['target_id'] or version != expected_api or magic not in expected_magic:
        raise AssertionError(f'Wrong target or ABI in {module}: {target_id}, {version:#x}, {magic:#x}')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--release', type=Path)
    parser.add_argument('--target', choices=tuple(TARGETS), default='sansaclipplus')
    arguments = parser.parse_args()
    if sys.platform != 'win32':
        parser.error('This test must run on native Windows, not WSL or Wine')
    target = TARGETS[arguments.target]
    release = confined_path(arguments.release or _project_materials_root(ROOT, 'installfiles') / target['release'],
                            _project_materials_root(ROOT, 'installfiles')).resolve(strict=True)
    if release.parent != _project_materials_root(ROOT, 'installfiles'):
        raise RuntimeError('Expected a package directly inside installfiles')
    native = windows_backend()
    native.ensure_unused(release / 'rockboxui.exe')
    relocated = release.with_name(f'Symulator próbny {target["label"]}')
    if relocated.exists():
        raise RuntimeError('Unicode relocation destination already exists')
    timestamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    results = confined_path(_project_materials_root(ROOT) / 'windows-package-tests' / timestamp,
                            _project_materials_root(ROOT))
    results.mkdir(parents=True)
    report = {'passed': False, 'platform': platform.platform(), 'target': arguments.target,
              'checks': [], 'runs': []}
    original = inventory(release)
    current = release
    print(f'Native package evidence: {results}', flush=True)

    def validate_manifest(directory):
        manifest = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'))
        validate_manifest_target(manifest, arguments.target)
        for relative, expected in manifest['files'].items():
            path = confined_path(directory / relative, directory)
            if directory not in path.parents or digest(path) != expected:
                raise AssertionError(f'Package integrity failure: {relative}')
        return manifest

    def smoke(directory, label, real_audio, factory=False):
        executable = directory / 'rockboxui.exe'
        native.ensure_unused(executable)
        before = inventory(directory)
        standard = manifest.get('default_profile') == 'standard-en'
        layout = prepare_input_layout(executable, digest(executable)) if standard and arguments.target == 'hibyr1' else None
        import_profile = standard and (arguments.target != 'hibyr1' or not real_audio)
        config_path = directory / 'simdisk/.rockbox/config.cfg'
        clean_config = config_path.read_bytes()
        if factory:
            destination = results / label / 'packaged-config.cfg'
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.exists():
                raise RuntimeError('Factory profile evidence already exists')
            config_path.rename(destination)
        if import_profile:
            # Owned temporary input, moved to evidence after this run.
            shutil.copy2(directory / 'Accessible-Polish.cfg', directory / 'simdisk/Accessible-Polish.cfg')
        environment = dict(os.environ, SDL_VIDEODRIVER='windows')
        environment.pop('SDL_AUDIODRIVER', None)
        environment.pop('SDL_DISKAUDIOFILE', None)
        if not real_audio:
            environment['SDL_AUDIODRIVER'] = 'disk'
            environment['SDL_DISKAUDIOFILE'] = str(results / f'{label}-audio.raw')
        run = {'label': label, 'directory': str(directory), 'real_audio': real_audio}
        report['runs'].append(run)
        command = [str(executable)]
        if standard:
            command.append('--debugbuttons')
        if not real_audio:
            command.extend(['--audiodev', environment['SDL_DISKAUDIOFILE']])
        process = subprocess.Popen(command, cwd=results, env=environment,
                                   creationflags=subprocess.CREATE_NO_WINDOW)
        log = directory / 'simulator.log'
        inputs = None
        try:
            window = find_window(process.pid, environment)
            if layout is not None:
                inputs = PackageInputProbe(process, executable, window, layout, run)
            language = 'pl'
            if standard:
                # Only touchscreen builds emit list geometry. For button-only
                # targets the single activation probe and spoken root journey
                # below establish actual firmware readiness.
                if arguments.target == 'hibyr1':
                    ready = time.monotonic() + 25
                    while time.monotonic() < ready:
                        initial = log.read_text(encoding='utf-8', errors='replace') if log.exists() else ''
                        root_items = TARGETS[arguments.target]['root_items']
                        if re.search(r'A11Y list geometry:.*count=' + str(root_items) + r' selected=0', initial):
                            break
                        if process.poll() is not None:
                            raise AssertionError('Simulator exited before the root menu was ready')
                        time.sleep(0.05)
                    else:
                        raise AssertionError('Root menu was not ready for shortcut input')
                time.sleep(1.5)
                initial = log.read_text(encoding='utf-8', errors='replace') if log.exists() else ''
                if re.search(r'^TTS:', initial, re.MULTILINE):
                    raise AssertionError('Fresh standard profile unexpectedly speaks before activation')
                run['default_speech_disabled'] = True

                def press(key, settle=0.12):
                    if arguments.target == 'rg35xxh' and key == 'Left':
                        key = 'BackSpace'  # Console B; Left is list page-up.
                    if inputs is not None:
                        inputs.press('Right' if key == 'Return' else key)
                        time.sleep(settle)
                        return
                    if key == 'Return' and arguments.target != 'hibyr1':
                        key = 'space'  # Clip+/Zip Select; Return is not mapped.
                    send_key(process.pid, window, key, True, environment)
                    time.sleep(0.1)
                    send_key(process.pid, window, key, False, environment)
                    time.sleep(settle)

                if arguments.target == 'hibyr1':
                    inputs.press('Insert', clicks=3)
                    time.sleep(1)
                else:
                    for _ in range(3):
                        press('f' if arguments.target == 'rg35xxh' else 'Escape', 0.10)
                language = 'en'
                run['triple_power_sent'] = True
                run['shortcut_button'] = 'Select' if arguments.target == 'rg35xxh' else 'Power'
                # Require real activation before the optional CFG can enable speech.
                activation_deadline = time.monotonic() + 25
                while time.monotonic() < activation_deadline:
                    activated = log.read_text(encoding='utf-8', errors='replace') if log.exists() else ''
                    if 'TTS parameters: language=en variant= rate=175' in activated:
                        run['english_shortcut_activation_verified'] = True
                        break
                    if process.poll() is not None:
                        raise AssertionError(f'Early shortcut exit: {process.returncode}')
                    time.sleep(0.1)
                else:
                    raise AssertionError('Triple Power did not activate English speech before CFG import')
                if arguments.target != 'hibyr1':
                    root_journey = []
                    for key, expected in (('Down', 'Database'), ('Up', 'Files')):
                        offset = len(log.read_text(encoding='utf-8', errors='replace'))
                        press(key)
                        deadline = time.monotonic() + 12
                        while time.monotonic() < deadline:
                            spoken = log.read_text(encoding='utf-8', errors='replace')[offset:]
                            if (re.search(r'^TTS: ' + expected + r'\s*$', spoken, re.MULTILINE)
                                    and re.search(r'TTS utterance:[^\r\n]*' + expected, spoken)):
                                root_journey.append(dict(key=key, text=spoken))
                                break
                            if process.poll() is not None:
                                raise AssertionError('Simulator exited during the English root journey')
                            time.sleep(0.05)
                        else:
                            raise AssertionError('Missing actual English root speech: ' + expected)
                    run['english_root_readiness'] = root_journey
                if import_profile:
                    # Fresh root selection is Files; the private test disk has
                    # exactly one visible file, the optional profile.
                    press('Return', 0.8)
                    press('Return', 2.0)
                    press('Left', 0.8)
                    language = 'pl'
                    run['polish_profile_imported'] = True
                else:
                    run['english_shortcut_profile'] = True
            deadline = time.monotonic() + 25
            while time.monotonic() < deadline:
                text = log.read_text(encoding='utf-8', errors='replace') if log.exists() else ''
                if f'TTS parameters: language={language} variant= rate=175' in text:
                    break
                if process.poll() is not None:
                    raise AssertionError(f'Early package exit: {process.returncode}')
                time.sleep(0.1)
            else:
                raise AssertionError(f'No expected {language} speech after profile activation')
            native.set_hidden(process.pid, window, True)
            time.sleep(1)
            for key in ('Down', 'Up'):
                if inputs is not None:
                    inputs.press(key)
                else:
                    send_key(process.pid, window, key, True, environment)
                    time.sleep(0.15)
                    send_key(process.pid, window, key, False, environment)
                time.sleep(0.8)
            if arguments.target == 'rg35xxh' and standard:
                from test_accessibility_labels import phrases
                labels = phrases('polski' if language == 'pl' else 'english', target='rg35xxh')
                journey = []

                def console_step(key, identifier):
                    expected = labels[identifier]['voice']
                    offset = len(log.read_text(encoding='utf-8', errors='replace'))
                    press(key)
                    deadline = time.monotonic() + 12
                    while time.monotonic() < deadline:
                        spoken = log.read_text(encoding='utf-8', errors='replace')[offset:]
                        if (re.search(r'^TTS: ' + re.escape(expected) + r'\s*$', spoken, re.MULTILINE)
                                and re.search(r'TTS utterance:[^\r\n]*' + re.escape(expected), spoken)):
                            journey.append(dict(key=key, identifier=identifier, speech=spoken))
                            return
                        if process.poll() is not None:
                            raise AssertionError('Console menu exited during speech validation')
                        time.sleep(0.05)
                    raise AssertionError('Missing actual console speech: ' + identifier)

                # The preceding root journey returns to Files. Enter Settings,
                # then the target-only third category after Sound and Playback.
                press('Down'); press('Down')
                console_step('Down', 'LANG_SETTINGS')
                press('Return', 0.8); press('Down')
                console_step('Down', 'LANG_RG_PLATFORM')
                console_step('Return', 'LANG_RG_INFO')
                console_step('Down', 'LANG_RG_BLUETOOTH')
                console_step('Return', 'LANG_RG_STATUS')
                console_step('Return', 'LANG_RG_UNAVAILABLE')
                run['console_menu_journey'] = journey
                run['pc_radio_control_unavailable'] = True
            shutdown(process, window, environment, keys=('g','c') if arguments.target == 'rg35xxh' else ('Escape',))
            text = log.read_text(encoding='utf-8', errors='replace')
            parameters = (f'TTS parameters: language={language} variant= rate=175 pitch=50 '
                          'volume=100 range=50 wordgap=0 punctuation=0')
            if parameters not in text:
                raise AssertionError('Clean default parameters did not reach the synthesizer')
            drivers = re.findall(r'^\s*(\w+) \(active\)', text, re.MULTILINE)
            run['audio_drivers'] = drivers
            if real_audio and not any(driver in ('wasapi', 'directsound', 'winmm') for driver in drivers):
                raise AssertionError(f'No active native Windows output: {drivers}')
            if 'Unable to open audio' in text or 'TTS error' in text:
                raise AssertionError('Packaged simulator reports an audio/TTS error')
            label_text = 'TTS: Biblioteka' if language == 'pl' else 'TTS: Database'
            if label_text not in text or len(re.findall(r'^TTS:', text, re.MULTILINE)) < 4:
                raise AssertionError('Missing actual package menu-navigation speech')
            if standard:
                # Rockbox stages changed settings in config.cfg.new and promotes
                # that file at the next boot; config.cfg still has the old values.
                saved_path = config_path.with_name('config.cfg.new')
                if not saved_path.is_file():
                    raise AssertionError('Activated settings were not staged for the next boot')
                saved = saved_path.read_text(encoding='utf-8')
                if 'tts enabled: on' not in saved or 'accessibility touch enabled:' in saved:
                    raise AssertionError('Activation not saved, or import-only touch alias leaked into config.cfg')
                if import_profile and 'polski' not in saved:
                    raise AssertionError('Polish CFG import did not persist its language')
                if arguments.target == 'hibyr1':
                    touch = directory / 'simdisk/.rockbox/accessibility.cfg'
                    if '\nenabled:1\n' not in touch.read_text(encoding='utf-8'):
                        raise AssertionError('Requested touch exploration was not enabled and saved')
                    run['touch_enabled_and_saved'] = True
            run['exit_code'] = process.returncode
            run['passed'] = True
        finally:
            if inputs is not None:
                inputs.close()
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)
            native.ensure_unused(executable)
            if standard and (not config_path.exists() or config_path.read_bytes() != clean_config):
                destination = results / label / 'activated-config.cfg'
                destination.parent.mkdir(parents=True, exist_ok=True)
                if destination.exists():
                    raise RuntimeError('Activation evidence destination already exists')
                if config_path.exists():
                    config_path.rename(destination)
                config_path.write_bytes(clean_config)
                run['clean_config_restored'] = True
            after = inventory(directory)
            modified = [path for path, expected in before.items() if after.get(path) != expected]
            run['modified_package_files'] = modified
            created = sorted(set(after) - set(before))
            run['created_runtime_files'] = created
            for relative in created:
                source = (directory / relative).resolve(strict=True)
                destination = (results / label / relative).resolve()
                if directory not in source.parents or results not in destination.parents or destination.exists():
                    raise RuntimeError('Unsafe runtime evidence move')
                destination.parent.mkdir(parents=True, exist_ok=True)
                source.rename(destination)
                if digest(destination) != after[relative]:
                    raise AssertionError('Runtime evidence integrity failure')
            if modified:
                raise AssertionError(f'Smoke test modified installed package assets: {modified}')

    def locked_log_error(directory):
        executable = directory / 'rockboxui.exe'
        native.ensure_unused(executable)
        log = directory / 'simulator.log'
        if log.exists():
            raise RuntimeError('Refusing to lock a pre-existing user log')
        create_file = native.kernel32.CreateFileW
        create_file.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                               wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        create_file.restype = wintypes.HANDLE
        lock = create_file(str(log), 0xc0000000, 0, None, 1, 0x80, None)
        if lock == wintypes.HANDLE(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        process = None
        try:
            process = subprocess.Popen([str(executable)], cwd=results,
                                       creationflags=subprocess.CREATE_NO_WINDOW)
            dialog = None
            for attempt in range(100):
                windows = []

                @native.window_callback
                def inspect_window(window, parameter):
                    if native.owns_window(process.pid, window):
                        class_name = ctypes.create_unicode_buffer(256)
                        native.user32.GetClassNameW(window, class_name, len(class_name))
                        if class_name.value == '#32770':
                            windows.append(window)
                    return True

                native.user32.EnumWindows(inspect_window, 0)
                if windows:
                    dialog = windows[0]
                    break
                if process.poll() is not None:
                    raise AssertionError('No native error dialog for locked local log')
                time.sleep(0.1)
            if not dialog:
                raise AssertionError('Timed out waiting for local-write failure dialog')
            get_text = native.user32.GetWindowTextW
            get_text.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
            get_text.restype = ctypes.c_int
            enum_children = native.user32.EnumChildWindows
            enum_children.argtypes = [wintypes.HWND, native.window_callback, wintypes.LPARAM]
            enum_children.restype = wintypes.BOOL
            texts = []

            @native.window_callback
            def inspect_child(window, parameter):
                text = ctypes.create_unicode_buffer(4096)
                get_text(window, text, len(text))
                texts.append(text.value)
                return True

            enum_children(dialog, inspect_child, 0)
            text = '\n'.join(texts)
            if 'Nie mo' not in text or 'Cannot open simulator.log' not in text or 'No profile' not in text:
                raise AssertionError('Incomplete bilingual/no-fallback startup error')
            (results / 'locked-log-dialog.txt').write_text(text, encoding='utf-8')
            if not native.owns_window(process.pid, dialog):
                raise RuntimeError('Error dialog no longer belongs to the test')
            if not native.user32.PostMessageW(dialog, 0x0010, 0, 0):
                raise ctypes.WinError(ctypes.get_last_error())
            process.wait(timeout=10)
            if process.returncode != 1:
                raise AssertionError(f'Unexpected startup failure status: {process.returncode}')
        finally:
            if process is not None and process.poll() is None:
                process.terminate()
                process.wait(timeout=10)
            native.kernel32.CloseHandle(lock)
            native.ensure_unused(executable)
            destination = results / 'locked-log-fixture.log'
            if destination.exists() or log.resolve().parent != directory:
                raise RuntimeError('Unsafe log fixture move')
            expected = digest(log)
            log.rename(destination)
            if digest(destination) != expected:
                raise AssertionError('Log fixture integrity failure')

    try:
        manifest = validate_manifest(release)
        report['default_settings'] = validate_clean_profile(release, manifest)
        report['checks'].append('clean default profile without user files, resume state or test markers')
        if manifest.get('sonic_revision') != 'fbf75c3d6d846bad3bb3d456cbc5d07d9fd8c104':
            raise AssertionError('Missing exact Sonic source provenance')
        if digest(release / 'Sonic-LICENSE.txt') != digest(ROOT / 'lib/espeak/sonic/LICENSE'):
            raise AssertionError('Sonic license was not preserved')
        if digest(release / 'Sonic-PROVENANCE.md') != digest(ROOT / 'lib/espeak/sonic/README.md'):
            raise AssertionError('Sonic provenance was not preserved')
        report['checks'].append('exact bundled Sonic license and provenance')
        if manifest.get('plugin_abi') not in (0xe007, 0xe008):
            raise AssertionError('Package metadata does not identify the integrated plugin ABI')
        report['manifest_files'] = len(manifest['files'])
        report['checks'].append('all initial package SHA-256 hashes match')
        image = (release / 'rockboxui.exe').read_bytes()
        offset = struct.unpack_from('<I', image, 0x3c)[0]
        if image[:2] != b'MZ' or image[offset:offset + 4] != b'PE\0\0':
            raise AssertionError('Not a Windows PE executable')
        if struct.unpack_from('<H', image, offset + 4)[0] != 0x8664:
            raise AssertionError('Not a native x64 executable')
        if struct.unpack_from('<H', image, offset + 24 + 68)[0] != 2:
            raise AssertionError('The executable unexpectedly uses the console subsystem')
        report['checks'].append('native x64 GUI executable, not a console or WSL launcher')
        modules = [path for path in release.rglob('*') if path.suffix in ('.codec', '.rock', '.ovl')]
        if not modules:
            raise AssertionError('No installed codecs/plugins')
        for module in modules:
            contents = module.read_bytes()
            header = struct.unpack_from('<I', contents, 0x3c)[0]
            if (contents[:2] != b'MZ' or contents[header:header + 4] != b'PE\0\0' or
                    struct.unpack_from('<H', contents, header + 4)[0] != 0x8664):
                raise AssertionError(f'Wrong module architecture: {module}')
            validate_module_identity(module_header(contents), module, arguments.target, manifest["plugin_abi"])
            if module.suffix == '.ovl':
                plugin_api = struct.unpack_from('<H', contents, module_header_offset(contents) + 40)[0]
                if plugin_api != manifest["plugin_abi"]:
                    raise AssertionError(f'Wrong embedded plugin ABI in image decoder: {module}')
        report['native_modules'] = len(modules)
        report['checks'].append('all installed codecs and plugins are native x64 modules')
        report['checks'].append(f'all module exports have {target["label"]} target and matching codec/eSpeak plugin ABI')
        sys.path.insert(0, str(ROOT / 'lib/espeak'))
        from data_provenance import supplied_source
        source = supplied_source() / 'espeak-data'
        data = release / 'simdisk/.rockbox/espeak-data'
        if inventory(source) != inventory(data):
            raise AssertionError('eSpeak data differs from supplied checkout')
        report['checks'].append('all supplied engine data preserved exactly')
        smoke(release, 'normal-wasapi', True)
        report['checks'].append('native audio startup, keyboard speech and clean shutdown from foreign CWD')
        native.ensure_unused(release / 'rockboxui.exe')
        if inventory(release) != original:
            raise AssertionError('Unexpected files before package relocation')
        if relocated.parent.resolve() != release.parent or relocated.exists():
            raise RuntimeError('Unsafe package relocation')
        release.rename(relocated)
        current = relocated
        if inventory(current) != original:
            raise AssertionError('Package relocation changed file contents')
        smoke(current, 'unicode-path', False)
        report['checks'].append('program directory with Polish characters/spaces, without executable copies')
        native.ensure_unused(current / 'rockboxui.exe')
        if release.exists() or current.parent.resolve() != release.parent:
            raise RuntimeError('Unsafe package restoration')
        current.rename(release)
        current = release
        if manifest.get('default_profile') == 'standard-en':
            smoke(release, 'factory-defaults', False, factory=True)
            report['checks'].append('compiled factory defaults without config.cfg: silent English; target triple Power and optional Polish import')
        locked_log_error(release)
        report['checks'].append('locked local log produces bilingual native error and exits, without fallback')
        validate_manifest(release)
        validate_clean_profile(release, manifest)
        if inventory(release) != original:
            raise AssertionError('The clean release changed after both smoke tests')
        report['checks'].append('clean release restored; runtime evidence moved into Workspace with hashes')
        report['passed'] = True
    except Exception as error:
        report['error'] = str(error)
        raise
    finally:
        if current == relocated and relocated.exists() and not release.exists():
            native.ensure_unused(relocated / 'rockboxui.exe')
            relocated.rename(release)
        (results / 'report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
