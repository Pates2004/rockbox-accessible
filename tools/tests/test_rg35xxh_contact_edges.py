"""Exercise real action polling before its native context/release filters."""
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import unittest
import uuid

from test_sansa_power_shortcut import PREAMBLE
from test_hiby_r1_keymap import without_includes
from test_tts_coverage import extract_block
from project_materials import project_materials_root

ROOT = Path(__file__).resolve().parents[2]


class ContactEdgeTests(unittest.TestCase):
    def test_consumed_releases_are_observed_before_native_filters(self):
        compiler = shlex.split(os.environ.get('CC', 'cc'))
        if not shutil.which(compiler[0]):
            self.skipTest('Host C compiler required')
        area = project_materials_root(ROOT)/'rg35xxh-contact-edge-tests'/uuid.uuid4().hex
        area.mkdir(parents=True)
        action = (ROOT/'apps/action.c').read_text(encoding='utf-8')
        types = action[action.index('typedef struct'):action.index('/* holds the action state')]
        paths = ('firmware/target/hosted/sdl/rg35xxh/button-target.h',
                 'firmware/export/button.h', 'apps/action.h')
        headers = '\n'.join(without_includes((ROOT/path).read_text(encoding='utf-8')) for path in paths)
        preamble = PREAMBLE.replace('#define HAVE_ACCESSIBILITY_POWER\n', '')
        preamble += '\n#define RG35XXH 1\n#define HAVE_BUTTON_AUXILIARY 1\n'
        mocks = r'''
static int queued, observed;
long button_get_w_tmo_with_auxiliary(int timeout) { (void)timeout; return queued; }
void accessibility_observe_button(int button) { observed=button; }
'''
        actual = extract_block(action, 'static inline bool action_poll_button(')
        old = actual.replace('    accessibility_observe_button(*button);\n', '')
        self.assertNotEqual(actual, old)
        old = old.replace('action_poll_button(', 'old_action_poll_button(', 1)
        main = r'''
int main(int argc,char **argv) {
    CHECK(argc==2);
    bool old=argv[1][0]=='o';
    for(int wait=0;wait<2;++wait) {
        action_last_t last={0};action_cur_t cur={0};
        last.wait_for_release=wait;last.button=BUTTON_A;last.context=CONTEXT_STD;
        cur.context=CONTEXT_SETTINGS;cur.timeout=1;
        queued=BUTTON_A|BUTTON_REL;observed=-1;
        CHECK(old?old_action_poll_button(&last,&cur):action_poll_button(&last,&cur));
        CHECK(cur.button==ACTION_NONE);
        CHECK(observed==(BUTTON_A|BUTTON_REL));
        CHECK(!last.wait_for_release);
        CHECK(last.button==(BUTTON_A|BUTTON_REL));
    }
    puts("PASS: native context and wait filters retain complete observed release edges");
    return 0;
}
'''
        source = area/'contact.c'
        source.write_text(preamble+headers+types+mocks+
                          extract_block(action, 'static inline bool has_flag(')+actual+old+main)
        binary = source.with_suffix('.exe' if os.name=='nt' else '.out')
        command = compiler+['-std=gnu11','-O2','-Wall','-Wextra','-Werror',
                            '-fsanitize=undefined','-fno-sanitize-recover=all',
                            str(source),'-o',str(binary)]
        result = subprocess.run(command,capture_output=True,text=True,timeout=60)
        source.with_suffix('.compile.log').write_text(result.stdout+result.stderr)
        self.assertEqual(result.returncode,0,result.stderr)
        runs = []
        for label, expected in (('actual',0),('old',101)):
            result = subprocess.run([str(binary),label],capture_output=True,text=True,timeout=10)
            source.with_suffix('.'+label+'.log').write_text(result.stdout+result.stderr)
            self.assertEqual(result.returncode,expected,result.stdout+result.stderr)
            runs.append(dict(label=label,exit=result.returncode))
        inputs = [Path(__file__), ROOT/'apps/action.c', *(ROOT/path for path in paths),
                  *(ROOT/'tools/tests'/name for name in ('test_sansa_power_shortcut.py',
                    'test_hiby_r1_keymap.py','test_tts_coverage.py')),
                  ROOT/'tools/project_materials.py']
        source.with_suffix('.json').write_text(json.dumps(dict(passed=True,argv=command,runs=runs,
            sources={str(path.relative_to(ROOT)):hashlib.sha256(path.read_bytes()).hexdigest()
                     for path in inputs}),indent=2)+'\n')
