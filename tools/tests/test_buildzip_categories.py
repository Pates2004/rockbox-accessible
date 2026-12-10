"""Run actual category installation with LF/CRLF and a causal old-parser control."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from project_materials import project_materials_root


@unittest.skipUnless(os.name == 'posix' and shutil.which('perl'),
                     'POSIX Perl is required; Windows text-mode input translates CRLF')
class CategoryPackagingTests(unittest.TestCase):
    def test_real_category_moves_ignore_windows_line_endings(self):
        source_path = ROOT / 'tools/buildzip.pl'
        original = source_path.read_bytes()
        source = original.decode('utf-8')
        start = source.index('    open CATEGORIES,')
        end = source.index('    glob_unlink("$temp_dir/rocks/*.lua")', start)
        block = source[start:end]
        strip = '$line =~ s/\\r?\\n\\z//;'
        self.assertEqual(block.count(strip), 1)
        mkdir = source[source.index('sub glob_mkdir {'):source.index('sub glob_install {')]
        program = ('use strict; use File::Copy; use File::Path qw(mkpath);\n'
                   'my ($ROOT, $temp_dir) = @ARGV; my $verbose=0;\n' + mkdir + block)
        area = project_materials_root(ROOT) / 'buildzip-category-tests' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        area.mkdir(parents=True)
        expected = {'rocks/apps/visible.rock': b'app', 'rocks/viewers/image.rock': b'viewer',
                    'rocks/viewers/image.ovl': b'overlay', 'rocks/viewers/luaview.lua': b'lua',
                    'rocks/games/sgt_puzzles/sgt-sample.rock': b'puzzle'}
        rows = b'visible,apps\nimage,viewers\nsgt-sample,games\nluaview,viewers\n'
        reports = []
        for label, newline, legacy in (('lf', b'\n', False), ('crlf', b'\r\n', False),
                                        ('old-crlf', b'\r\n', True)):
            run = area / label
            data = run / 'source/apps/plugins'
            data.mkdir(parents=True)
            (data / 'CATEGORIES').write_bytes(rows.replace(b'\n', newline))
            output = run / 'package'
            for category in ('apps', 'viewers', 'games', 'demos'):
                (output / 'rocks' / category).mkdir(parents=True)
            for name, content in expected.items():
                (output / 'rocks' / Path(name).name).write_bytes(content)
            script = run / 'category.pl'
            script.write_text(program.replace(strip, '', 1) if legacy else program, encoding='utf-8')
            result = subprocess.run(['perl', str(script), str(run / 'source'), str(output)],
                                    capture_output=True, timeout=15)
            (run / 'stdout.log').write_bytes(result.stdout)
            (run / 'stderr.log').write_bytes(result.stderr)
            self.assertEqual(result.returncode, 0, result.stderr.decode(errors='replace'))
            actual = {path.relative_to(output).as_posix(): path.read_bytes()
                      for path in output.rglob('*') if path.is_file()}
            reports.append(dict(label=label, exit=result.returncode, correct=actual == expected,
                                paths=list(actual)))
            if legacy:
                self.assertNotEqual(actual, expected)
                self.assertTrue(any('\r' in name for name in actual), 'Old parser did not reproduce unsafe ZIP names')
            else:
                self.assertEqual(actual, expected)
                self.assertFalse(any('\r' in name for name in actual))
        self.assertEqual(source_path.read_bytes(), original)
        (area / 'report.json').write_text(json.dumps(dict(passed=True,
            source_sha256=hashlib.sha256(original).hexdigest(), cases=reports), indent=2) + '\n')
        print('Actual category/overlay/Lua/puzzle packaging evidence:', area, flush=True)


if __name__ == '__main__':
    unittest.main()
