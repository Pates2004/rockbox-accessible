"""Run actual result speech and shutdown code with controlled clock/input only."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest

from test_hiby_power_ui import extract_function

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from project_materials import project_materials_root


@unittest.skipUnless(os.name == 'posix' and shutil.which('gcc'), 'POSIX C fixture required')
class ShutdownSpeechTests(unittest.TestCase):
    def setUp(self):
        self.area = project_materials_root(ROOT) / 'rg35xxh-shutdown-speech-tests' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        self.area.mkdir(parents=True)

    def compile(self, label, body, inputs):
        source = self.area / (label + '.c')
        source.write_text(body, encoding='utf-8')
        executable = self.area / label
        result = subprocess.run(['gcc', '-std=c11', '-O1', '-Wall', '-Wextra', '-Werror',
                                 '-iquote', str(self.area), '-iquote', str(ROOT / 'apps'),
                                 str(source), '-o', str(executable)], capture_output=True, text=True, timeout=60)
        (self.area / (label + '-compile.log')).write_text(result.stdout + result.stderr)
        (self.area / (label + '-sources.json')).write_text(json.dumps({str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [Path(__file__), ROOT / 'tools/tests/test_hiby_power_ui.py', *inputs]}, indent=2) + '\n')
        self.assertEqual(result.returncode, 0, result.stderr)
        return executable

    def run_case(self, executable, *arguments, expected=0):
        result = subprocess.run([str(executable), *map(str, arguments)], capture_output=True, text=True, timeout=5)
        (self.area / (executable.name + '-' + '-'.join(map(str, arguments)) + '.log')).write_text(result.stdout + result.stderr)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)

    def test_result_waits_for_pcm_and_remains_bounded_and_responsive(self):
        source = ROOT / 'apps/menus/rg35xxh_menu.c'
        actual = extract_function(source.read_text(), 'result_message')
        old_shape = actual.replace('while (tts_output_uses_synthesis() && TIME_BEFORE',
                                   'while (tts_output_uses_synthesis() && tts_is_busy() && TIME_BEFORE')
        self.assertNotEqual(actual, old_shape)
        old_shape = old_shape.replace('result_message(', 'old_result_message(', 1)
        system = ROOT / 'firmware/export/system.h'
        timing = '\n'.join(re.findall(r'^#define TIME_(?:AFTER|BEFORE)\([^\n]+', system.read_text(), re.M)) + '\n'
        (self.area / 'config.h').write_text('/* Narrow result-message fixture, no generated target headers. */\n#define HAVE_ESPEAK 1\n')
        fixture = r'''
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include "config.h"
#include "voice_thread.h"
#include "tts.h"
#define HZ 100
#define CONTEXT_STD 1
#define ACTION_STD_CANCEL 2
#define ACTION_STD_MENU 3
#define SYS_USB_CONNECTED 4
#define SYS_POWEROFF 5
static long current_tick;
static int mode, polls, progress_reads, power_events;
static void talk_id(int id,bool enqueue){(void)id;(void)enqueue;}
static const char *str(int id){(void)id;return "owned result";}
static void splashf_silent(int ticks,const char *format,...){(void)format;current_tick+=ticks;}
static int get_action(int context,int ticks){
    (void)context;current_tick+=ticks;++polls;
    return mode==2?ACTION_STD_CANCEL:mode==5?SYS_POWEROFF:0;
}
static void default_event_handler(int action){if(action==SYS_POWEROFF)++power_events;}
bool tts_output_uses_synthesis(void){return mode!=4 && !power_events;}
bool tts_is_busy(void){return mode==1?current_tick<150:mode==2;}
void voice_pcm_get_progress(struct voice_pcm_progress *progress){
    ++progress_reads;
    progress->elapsed_us=mode==3?0:(uint64_t)current_tick*10000;
    progress->end_us=mode==1?3500000:2500000;
}
'''
        main = r'''
int main(int argc,char **argv){
    if(argc!=3)return 2;
    mode=atoi(argv[2]);
    if(atoi(argv[1]))old_result_message(1);else result_message(1);
    const long expected[]={250,350,110,1100,100,110};
    printf("mode=%d tick=%ld expected=%ld polls=%d progress=%d power=%d\n",mode,current_tick,expected[mode],polls,progress_reads,power_events);
    return current_tick==expected[mode] && power_events==(mode==5) && (mode!=4 || !progress_reads)?0:1;
}
'''
        executable = self.compile('speech', timing + fixture + actual + old_shape + main,
                                  [source, system, ROOT / 'apps/tts.h', ROOT / 'apps/voice_thread.h'])
        for mode in range(6):
            with self.subTest(mode=mode):
                self.run_case(executable, 0, mode)
        self.run_case(executable, 1, 0, expected=1)
        self.run_case(executable, 1, 1, expected=1)

    def test_shutdown_requires_whole_chord_and_keeps_legacy_button_semantics(self):
        driver = ROOT / 'firmware/drivers/button.c'
        target = ROOT / 'firmware/export/config/rg35xxh.h'
        buttons = ROOT / 'firmware/target/hosted/sdl/rg35xxh/button-target.h'
        text = driver.read_text()
        default = re.search(r'#ifndef POWEROFF_BUTTON_MATCH\n#define POWEROFF_BUTTON_MATCH[^\n]+\n#endif', text).group(0)
        start = text.rfind('#ifdef HAVE_SW_POWEROFF', 0, text.index('repeat_count++;'))
        lines, depth, block = text[start:].splitlines(), 0, []
        for line in lines:
            block.append(line)
            if re.match(r'\s*#\s*(if|ifdef|ifndef)\b', line):
                depth += 1
            elif re.match(r'\s*#\s*endif\b', line):
                depth -= 1
                if not depth:
                    break
        actual = '\n'.join(block)
        self.assertIn('repeat_count > POWEROFF_COUNT', actual)
        # The previous any-bit expression must reproduce unsafe single-button shutdown.
        old_shape = actual.replace('POWEROFF_BUTTON_MATCH(btn)', '(btn & POWEROFF_BUTTON)')
        self.assertNotEqual(actual, old_shape)
        prefix = r'''
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#define PLATFORM_NATIVE 1
#define PLATFORM_HOSTED 2
#define PLATFORM_SDL 4
'''
        fixture = r'''
static bool enable_sw_poweroff=true;
static int repeat_count, soft, hard;
static void sys_poweroff(void){++soft;}
'''
        # RG hosted builds must never call native hard power-off (no stub provided).
        functions = 'static void current_tick_block(int btn){\n' + actual + '\n}\nstatic void old_tick_block(int btn){\n' + old_shape + '\n}\n'
        legacy = '#undef POWEROFF_BUTTON_MATCH\n' + default + '\nstatic bool legacy_match(int btn){return POWEROFF_BUTTON_MATCH(btn);}\n'
        main = r'''
int main(int argc,char **argv){
    if(argc!=3)return 2;
    int mode=atoi(argv[2]);
    const int masks[]={POWEROFF_BUTTON,BUTTON_START,BUTTON_R2,BUTTON_SELECT,POWEROFF_BUTTON|BUTTON_A,POWEROFF_BUTTON,POWEROFF_BUTTON};
    repeat_count=mode==5?POWEROFF_COUNT-1:POWEROFF_COUNT;
    enable_sw_poweroff=mode!=6;
    if(atoi(argv[1]))old_tick_block(masks[mode]);else current_tick_block(masks[mode]);
    printf("mode=%d soft=%d hard=%d legacy_start=%d legacy_r2=%d\n",mode,soft,hard,legacy_match(BUTTON_START),legacy_match(BUTTON_R2));
    return soft==(mode==0) && !hard && legacy_match(BUTTON_START) && legacy_match(BUTTON_R2) && !legacy_match(BUTTON_SELECT)?0:1;
}
'''
        executable = self.compile('shutdown', prefix + target.read_text() + buttons.read_text() + default + '\n' + fixture + functions + legacy + main,
                                  [driver, target, buttons])
        for mode in range(7):
            with self.subTest(mode=mode):
                self.run_case(executable, 0, mode)
        self.run_case(executable, 1, 1, expected=1)
        self.run_case(executable, 1, 2, expected=1)
        # Causal original missing-feature control: disabled block cannot post exit.
        disabled = actual.replace('#ifdef HAVE_SW_POWEROFF', '#if 0', 1)
        missing = functions.replace(actual, disabled, 1)
        # Retain use of the parameter and global in the disabled projection.
        missing = missing.replace('static void current_tick_block(int btn){',
                                  'static void current_tick_block(int btn){ (void)btn; (void)enable_sw_poweroff;')
        executable = self.compile('missing-feature', prefix + target.read_text() + buttons.read_text() + default + '\n' + fixture + missing + legacy + main,
                                  [driver, target, buttons])
        self.run_case(executable, 0, 0, expected=1)


if __name__ == '__main__':
    unittest.main()
