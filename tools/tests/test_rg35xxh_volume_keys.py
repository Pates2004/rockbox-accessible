"""Exercise the actual Linux key-state reader with controlled OS endpoints."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from project_materials import project_materials_root


@unittest.skipUnless(os.name == 'posix' and shutil.which('sdl2-config'), 'Requires WSL SDL2 headers')
class VolumeKeyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.area = project_materials_root(ROOT) / 'rg35xxh-volume-key-tests' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        cls.area.mkdir(parents=True)
        target = ROOT / 'firmware/target/hosted/sdl/rg35xxh'
        paths = [target / name for name in ('volume-keys.c', 'volume-keys.h', 'button-target.h')]
        paths += [Path(__file__), ROOT / 'tools/tests/fixtures/rg35xxh_volume_keys.c']
        cls.sources = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        (cls.area / 'config.h').write_text('#define RG35XXH\n')
        (cls.area / 'button.h').write_text('#include "button-target.h"\n')
        preamble = r'''
#define _GNU_SOURCE
#include <assert.h>
#include <fcntl.h>
#include <glob.h>
#include <linux/input.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <SDL.h>
static int fake_open(const char *, int, ...);
static int fake_close(int);
static int fake_fstat(int, struct stat *);
static int fake_glob(const char *, int, int (*)(const char *, int), glob_t *);
static void fake_globfree(glob_t *);
static int fake_ioctl(int, unsigned long, ...);
static Uint32 fake_ticks(void);
#define open fake_open
#define close fake_close
#define fstat fake_fstat
#define glob fake_glob
#define globfree fake_globfree
#define ioctl fake_ioctl
#define SDL_GetTicks fake_ticks
'''
        unit = cls.area / 'actual-volume.c'
        unit.write_text(preamble + '#include "' + (target / 'volume-keys.c').as_posix() + '"\n' +
                        (ROOT / 'tools/tests/fixtures/rg35xxh_volume_keys.c').read_text())
        cls.executable = cls.area / 'volume'
        flags = shlex.split(subprocess.check_output(['sdl2-config', '--cflags'], text=True))
        command = ['gcc', '-std=c99', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                   '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                   '-I' + str(cls.area), '-I' + str(target), str(unit), '-o', str(cls.executable), *flags]
        result = subprocess.run(command, capture_output=True, text=True, timeout=60)
        (cls.area / 'compile.log').write_text(shlex.join(command) + '\n' + result.stdout + result.stderr)
        (cls.area / 'sources.json').write_text(json.dumps(cls.sources, indent=2) + '\n')
        if result.returncode:
            raise AssertionError(result.stderr)

    def run_case(self, number):
        result = subprocess.run([str(self.executable), str(number)], capture_output=True, text=True, timeout=10)
        (self.area / ('case-' + str(number) + '.json')).write_text(json.dumps(dict(exit=result.returncode, stdout=result.stdout, stderr=result.stderr), indent=2) + '\n')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.sources, {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in self.sources})

    def test_missing_devices_keep_sdl_and_rate_limit_discovery(self): self.run_case(0)
    def test_native_state_owns_duplicates_and_releases_sdl_stale_press(self): self.run_case(1)
    def test_capabilities_choose_ownership_per_volume_direction(self): self.run_case(2)
    def test_permissions_regular_files_and_nonvolume_devices_fall_back(self): self.run_case(3)
    def test_disconnection_clears_state_and_hotplug_recovers(self): self.run_case(4)
    def test_independent_devices_preserve_other_buttons(self): self.run_case(5)
    def test_discovery_and_descriptors_are_bounded_and_closed(self): self.run_case(6)
    def test_tick_wrap_keeps_refresh_deadline(self): self.run_case(7)


if __name__ == '__main__': unittest.main()
