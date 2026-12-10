"""Exercise the actual audio-routing menu without changing host audio devices."""
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest
from test_hiby_power_ui import extract_function

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
from project_materials import project_materials_root

@unittest.skipUnless(os.name=='posix' and shutil.which('gcc'),'POSIX C fixture required')
class AudioMenuTests(unittest.TestCase):
    def test_public_actions_apply_console_volume_and_preserve_other_actions(self):
        from test_hiby_r1_keymap import PREAMBLE, ENTRY_PROBE, function, without_includes
        area=project_materials_root(ROOT)/'rg35xxh-volume-tests'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        area.mkdir(parents=True)
        action=(ROOT/'apps/action.c').read_text()
        start=action.index('typedef struct');end=action.index('/* holds the action state',start)
        preamble=PREAMBLE.replace('#define HIBY_R1\n','#define RG35XXH\n').replace('#define HAVE_TOUCHSCREEN\n','').replace('static long current_tick;\n','')
        headers='\n'.join(without_includes((ROOT/name).read_text()) for name in (
            'firmware/target/hosted/sdl/rg35xxh/button-target.h','firmware/export/button.h','apps/action.h'))
        prefix,wrappers=ENTRY_PROBE.split('int test_entry(',1)
        actual='\n'.join(function(action,name) for name in ('do_global_volume','get_action','get_custom_action'))
        main=r'''
int main(void) {
    for(int custom=0;custom<2;++custom) {
        if(test_entry(ACTION_LIST_VOLUP,custom)!=ACTION_NONE||test_entry_volume()!=1)return 1;
        if(test_entry(ACTION_LIST_VOLDOWN,custom)!=ACTION_NONE||test_entry_volume()!=-1)return 2;
        if(test_entry(ACTION_STD_OK,custom)!=ACTION_STD_OK||test_entry_volume()!=0)return 3;
    }
    return 0;
}
'''
        source=area/'actual-volume.c';source.write_text(preamble+headers+'\n#define HAVE_GLOBAL_ACCESSIBILITY_VOLUME\n'+action[start:end]+prefix+actual+'int test_entry('+wrappers+main)
        executable=area/'volume'
        result=subprocess.run(['gcc','-std=c99','-O1','-Wall','-Wextra','-Werror',str(source),'-o',str(executable)],capture_output=True,text=True,timeout=60)
        (area/'compile.log').write_text(result.stdout+result.stderr)
        self.assertEqual(result.returncode,0,result.stderr)
        result=subprocess.run([str(executable)],capture_output=True,text=True,timeout=5)
        self.assertEqual(result.returncode,0,result.stderr)

    def test_only_own_streams_move_after_confirmed_output_change(self):
        area=project_materials_root(ROOT)/'rg35xxh-audio-menu-tests'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        area.mkdir(parents=True)
        actual=extract_function((ROOT/'apps/menus/rg35xxh_menu.c').read_text(),'audio_output')
        ids=sorted(set(re.findall(r'\bLANG_[A-Z0-9_]+',actual)))
        fixture=r'''
#define _POSIX_C_SOURCE 200809L
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "rg35xxh.h"
static struct rg35xxh_command command;
static struct {char value[RG35XXH_PATH_MAX];} rows[64];
static int row_count,step,mode,errors,last=-1,moves;
static void rows_reset(void){row_count=0;}
static void row_add(const char *label,const char *value){(void)label;snprintf(rows[row_count++].value,sizeof(rows[0].value),"%s",value);}
static int choose(int id){(void)id;return row_count?0:-1;}
int rg35xxh_process_id(void){return 1234;}
static void result_message(int id){last=id;}
static const char *service(const char *a,const char *b){(void)b;return !strcmp(a,"pactl")?a:mode==1?"knulli-audio":NULL;}
static bool run(const char *const *argv,unsigned timeout,bool announce)
{
    (void)timeout;(void)announce;
    const char *value="";
    switch(step++){
    case 0:
        if(strcmp(argv[1],"list"))++errors;
        value=mode==1?"auto\tAutomatic\n":"2\tbluez_sink.target\tmodule-bluez5-device\n";break;
    case 1:
        if(strcmp(argv[1],mode==1?"set":"set-default-sink"))++errors;
        if(mode==4){last=LANG_RG_FAILED;return false;}break;
    case 2:
        if(strcmp(argv[0],"pactl")||strcmp(argv[1],"info"))++errors;
        value=mode==2?"Default Sink: old_sink\n":"Default Sink: bluez_sink.target\n";break;
    case 3:
        if(strcmp(argv[1],"list")||strcmp(argv[2],"sink-inputs"))++errors;
        value=mode==3?"Sink Input #11\n application.process.id = \"91234\"\n":
            "Sink Input #7\n application.process.id = \"1234\"\nSink Input #8\n application.process.id = \"91234\"\nSink Input #9\n application.process.id = \"1234\"\n";break;
    case 4: case 5:
        if(strcmp(argv[1],"move-sink-input")||strcmp(argv[2],step==5?"7":"9")||strcmp(argv[3],"bluez_sink.target"))++errors;
        ++moves;break;
    default:++errors;return false;
    }
    snprintf(command.output,sizeof(command.output),"%s",value);return true;
}
'''
        main=r'''
int main(int argc,char **argv){
    if(argc!=2)return 2;
    mode=atoi(argv[1]);audio_output();
    bool failed=mode==2||mode==4;
    printf("mode=%d steps=%d moves=%d message=%d errors=%d\n",mode,step,moves,last,errors);
    return errors||last!=(failed?LANG_RG_FAILED:LANG_RG_DONE)||moves!=(failed||mode==3?0:2);
}
'''
        source=area/'actual-audio.c';source.write_text('enum {'+','.join(ids)+'};\n'+fixture+actual+main)
        executable=area/'audio'
        result=subprocess.run(['gcc','-std=c11','-O1','-Wall','-Wextra','-Werror','-iquote',str(ROOT/'firmware/export'),str(source),'-o',str(executable)],capture_output=True,text=True,timeout=60)
        (area/'compile.log').write_text(result.stdout+result.stderr)
        self.assertEqual(result.returncode,0,result.stderr)
        for mode in range(5):
            with self.subTest(mode=mode):
                result=subprocess.run([str(executable),str(mode)],capture_output=True,text=True,timeout=5)
                (area/(str(mode)+'.log')).write_text(result.stdout+result.stderr)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)

if __name__=='__main__':unittest.main()
