"""Exercise the actual auxiliary tick producer with bounded queue failures."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from project_materials import project_materials_root
from test_button_queue_filter import function

ROOT = Path(__file__).resolve().parents[2]
PREAMBLE = r'''
#include <stdbool.h>
#include <stdint.h>
#include <limits.h>
#include <stdio.h>
#include <assert.h>
#define HZ 100
#define MAX(a,b) ((a)>(b)?(a):(b))
#define TIME_BEFORE(a,b) ((long)(a)-(long)(b)<0)
static long current_tick;
static unsigned int levels;
static bool full, refuse;
static unsigned int events[256];
static int count;
static unsigned int button_read_auxiliary(void) { return levels; }
static bool button_queue_full(void) { return full; }
static bool button_queue_try_post(int event, int data)
{
    assert(!full && !data && count < 256);
    if (refuse) return false;
    events[count++] = event; return true;
}
'''
CASES = r'''
int main(void)
{
    for (unsigned int index=0; index<BUTTON_AUXILIARY_COUNT; ++index)
    {
        int before=count;
        levels=1u<<index; full=true; button_auxiliary_tick();
        assert(count==before);
        full=false; refuse=true; button_auxiliary_tick(); assert(count==before);
        refuse=false; button_auxiliary_tick();
        assert(count==before+1 && events[before]==BUTTON_AUXILIARY(index));
        current_tick+=9; button_auxiliary_tick(); assert(count==before+1);
        current_tick+=1; button_auxiliary_tick();
        assert(count==before+2 && events[before+1]==(BUTTON_AUXILIARY(index)|BUTTON_REPEAT));
        levels=0; full=true; button_auxiliary_tick(); assert(count==before+2);
        full=false; refuse=true; button_auxiliary_tick(); assert(count==before+2);
        refuse=false; button_auxiliary_tick();
        assert(count==before+3 && events[before+2]==(BUTTON_AUXILIARY(index)|BUTTON_REL));
        button_auxiliary_tick(); assert(count==before+3);
    }
    levels=(1u<<BUTTON_AUXILIARY_COUNT)-1; button_auxiliary_tick();
    assert(auxiliary_posted==levels);
    levels=0; button_auxiliary_tick(); assert(!auxiliary_posted);
    /* A target's signed current_tick crosses its sign bit during normal uptime. */
    current_tick=LONG_MAX-5; levels=1; button_auxiliary_tick();
    int before=count;
    current_tick=(long)((unsigned long)current_tick+9); button_auxiliary_tick(); assert(count==before);
    current_tick=(long)((unsigned long)current_tick+1); button_auxiliary_tick(); assert(count==before+1);
    levels=0; button_auxiliary_tick(); assert(!auxiliary_posted);
    current_tick=-6; levels=1; button_auxiliary_tick(); before=count;
    current_tick=3; button_auxiliary_tick(); assert(count==before);
    current_tick=4; button_auxiliary_tick(); assert(count==before+1);
    puts("PASS: all auxiliary edges, queue refusal/full retry, simultaneous controls and clock wrap");
    return 0;
}
'''


@unittest.skipUnless(os.name == 'posix', 'Run the actual C fixture under WSL')
class AuxiliaryProducerTests(unittest.TestCase):
    def test_real_tick_preserves_edges_and_handles_clock_wrap(self):
        paths = ('firmware/drivers/button.c', 'firmware/export/button.h',
                 'firmware/target/hosted/sdl/rg35xxh/button-target.h')
        sources = {path:(ROOT/path).read_text(encoding='utf-8') for path in paths}
        area = project_materials_root(ROOT)/'controls-20261210'/('auxiliary-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
        area.mkdir(parents=True)
        source=sources[paths[0]]; header=sources[paths[1]]
        macros=header[header.index('#define BUTTON_NONE'):header.index('#define BUTTON_MULTIMEDIA_PLAYPAUSE')]
        target=sources[paths[2]]
        count_line=next(line for line in target.splitlines() if line.startswith('#define BUTTON_AUXILIARY_COUNT'))
        variables=source[source.index('static unsigned int auxiliary_posted;'):source.index('static void button_auxiliary_tick')]
        body=function(source,'button_auxiliary_tick')
        unit=area/'auxiliary.c';unit.write_text(PREAMBLE+macros+'\n'+count_line+'\n'+variables+body+CASES)
        command=['gcc','-std=c99','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all',str(unit),'-o',str(area/'auxiliary')]
        compiled=subprocess.run(command,capture_output=True,text=True,timeout=60)
        (area/'compile.log').write_text(compiled.stdout+compiled.stderr)
        self.assertEqual(compiled.returncode,0,compiled.stderr)
        run=subprocess.run([str(area/'auxiliary')],capture_output=True,text=True,timeout=10)
        (area/'run.log').write_text(run.stdout+run.stderr)
        (area/'result.json').write_text(json.dumps(dict(exit=run.returncode,source_sha256={path:hashlib.sha256((ROOT/path).read_bytes()).hexdigest() for path in paths},scope='Actual producer with faultable queue and virtual clock; no physical input acceptance'),indent=2)+'\n')
        self.assertEqual(run.returncode,0,run.stdout+run.stderr)
        tick=function(source,'button_tick')
        self.assertGreater(tick.index('button_auxiliary_tick();'),tick.index('lastdata = data;'))


if __name__ == '__main__': unittest.main()
