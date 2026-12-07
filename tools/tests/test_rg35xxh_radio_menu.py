"""Execute actual console radio flows with scripted service replies; no radios/GUI."""
import datetime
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

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
from project_materials import project_materials_root

CASES=(
    'bluez_powered_on','bluez_powered_off','stopped_daemon_hci_down',
    'absent_adapter_is_unknown','power_request_requires_observed_state',
    'cfw_disable_reads_hci_after_daemon_stops','cancel_stops_fallback_queries',
    'connman_does_not_confuse_bluetooth_with_wifi','connman_limits_wifi_section',
    'networkmanager_disabled','knulli_prefers_its_connman_backend',
    'wifi_enable_requires_readback','missing_tools_are_unavailable',
    'knulli_zero_exit_is_not_connection','connman_ready_exact_polish_ssid',
    'connman_wrong_ssid_is_not_connection','connman_idle_is_not_connection',
    'nmcli_exact_ssid_with_colon','nmcli_inactive_is_not_connection',
    'shutdown_reaps_command_before_system_event',
)

@unittest.skipUnless(os.name=='posix' and shutil.which('gcc'),'Requires isolated POSIX C compiler fixture')
class RadioMenuTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.area=project_materials_root(ROOT)/'rg35xxh-radio-menu-tests'/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        cls.area.mkdir(parents=True)
        source=ROOT/'apps/menus/rg35xxh_menu.c'
        text=source.read_text(encoding='utf-8')
        functions=('service','run_mode','run','query','bluetooth_state','power_message','bluetooth_power','wifi_state','wifi_power','wifi_connected','wifi_connect')
        actual='\n'.join(extract_function(text,name) for name in functions)
        identifiers=sorted(set(re.findall(r'\bLANG_[A-Z0-9_]+\b',actual)))
        definitions='enum {'+','.join(identifiers)+'};\n'
        fixture=r'''
#define _POSIX_C_SOURCE 200809L
#include <stdbool.h>
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "rg35xxh.h"
#define HZ 100
#define CONTEXT_STD 1
#define ACTION_STD_CANCEL 2
#define ACTION_STD_MENU 3
#define SYS_USB_CONNECTED 4
#define SYS_POWEROFF 5
static struct rg35xxh_command command;
struct reply { const char *program, *argument, *output; int code; bool cancel; };
static struct reply replies[4];
static int expected_count, calls, failures, last_message=-1, messages, capabilities;
static bool first_poll;
static int input_action=ACTION_STD_CANCEL, power_events;
static void default_event_handler(int action)
{
    if(action==SYS_POWEROFF){++power_events;if(command.active||!command.cancelled)++failures;}
}
static int kbd_input(char *buffer,int length,void *context)
{ (void)context; snprintf(buffer,length,"%s","Żółć: dom"); return 0; }
static const char *str(int id) { (void)id; return "fixture label"; }
static int talk_id(int id, bool enqueue) { (void)id; (void)enqueue; return 0; }
static void splashf_silent(int ticks,const char *format,...) { (void)ticks; (void)format; }
static void result_message(int id) { last_message=id; ++messages; }
bool rg35xxh_find_command(const char *name,char *path,size_t size)
{
    bool found=(!strcmp(name,"knulli-bluetooth")&&(capabilities&1)) ||
        (!strcmp(name,"knulli-wifi")&&(capabilities&2)) ||
        (!strcmp(name,"nmcli")&&(capabilities&4)) || !strcmp(name,"connmanctl");
    if(found) snprintf(path,size,"/owned/%s",name);
    return found;
}
bool rg35xxh_command_start(struct rg35xxh_command *item,const char *const *argv,unsigned timeout)
{
    (void)timeout;
    if(calls>=expected_count){++failures;return false;}
    struct reply *reply=&replies[calls++];
    if(strcmp(argv[0],reply->program)||strcmp(argv[1]?argv[1]:"",reply->argument)) ++failures;
    if(reply->code==999)return false;
    item->active=true;item->reaped=true;item->exit_code=reply->code;
    snprintf(item->output,sizeof(item->output),"%s",reply->output);
    first_poll=reply->cancel;
    return true;
}
bool rg35xxh_command_poll(struct rg35xxh_command *item)
{
    if(first_poll){first_poll=false;return false;}
    item->active=false;return true;
}
void rg35xxh_command_cancel(struct rg35xxh_command *item) { item->cancelled=true; item->exit_code=143; }
static int get_action(int context,int ticks) { (void)context; (void)ticks; return input_action; }
'''
        main=r'''
int main(int argc,char **argv)
{
    if(argc!=2)return 2;
    int number=atoi(argv[1]), expected=LANG_ON;
    const char *wifi_off="/net/connman/technology/bluetooth\nPowered = True\n/net/connman/technology/wifi\nPowered = False\n";
    switch(number){
    case 0: replies[0]=(struct reply){"bluetoothctl","show","Powered: yes\n",0,false};expected_count=1;break;
    case 1: replies[0]=(struct reply){"bluetoothctl","show","Powered: no\n",0,false};expected_count=1;expected=LANG_OFF;break;
    case 2: case 3:
        replies[0]=(struct reply){"bluetoothctl","show","daemon stopped",1,false};
        replies[1]=(struct reply){"hciconfig","hci0",number==2?"hci0: Type: Primary\n DOWN\n":"",0,false};
        expected_count=2;expected=number==2?LANG_OFF:LANG_RG_UNAVAILABLE;break;
    case 4:
        capabilities=1;replies[0]=(struct reply){"knulli-bluetooth","enable","",0,false};
        replies[1]=(struct reply){"bluetoothctl","show","Powered: no\n",0,false};
        expected_count=2;expected=LANG_RG_FAILED;break;
    case 5:
        capabilities=1;replies[0]=(struct reply){"knulli-bluetooth","disable","",0,false};
        replies[1]=(struct reply){"bluetoothctl","show","daemon stopped",1,false};
        replies[2]=(struct reply){"hciconfig","hci0","hci0: DOWN\n",0,false};
        expected_count=3;expected=LANG_OFF;break;
    case 6:
        replies[0]=(struct reply){"bluetoothctl","show","",0,true};
        expected_count=1;expected=LANG_RG_CANCELLED;break;
    case 19:
        replies[0]=(struct reply){"bluetoothctl","show","",0,true};
        input_action=SYS_POWEROFF;expected_count=1;expected=LANG_RG_CANCELLED;break;
    case 7: case 10:
        capabilities=number==10?6:0;
        replies[0]=(struct reply){"connmanctl","technologies",wifi_off,0,false};
        expected_count=1;expected=LANG_OFF;break;
    case 8:
        replies[0]=(struct reply){"connmanctl","technologies","/net/connman/technology/wifi\nName = wifi\n/net/connman/technology/bluetooth\nPowered = True\n",0,false};
        expected_count=1;expected=LANG_RG_UNAVAILABLE;break;
    case 9:
        capabilities=4;replies[0]=(struct reply){"nmcli","radio","disabled\n",0,false};
        expected_count=1;expected=LANG_OFF;break;
    case 11:
        capabilities=2;replies[0]=(struct reply){"knulli-wifi","enable","",0,false};
        replies[1]=(struct reply){"connmanctl","technologies",wifi_off,0,false};
        expected_count=2;expected=LANG_RG_FAILED;break;
    case 12:
        replies[0]=(struct reply){"bluetoothctl","show","",999,false};
        replies[1]=(struct reply){"hciconfig","hci0","",999,false};
        expected_count=2;expected=LANG_RG_UNAVAILABLE;break;
    case 13: case 14: case 15: case 16: case 17: case 18:
        capabilities=number>=17?4:2;
        replies[0]=(struct reply){number>=17?"nmcli":"knulli-wifi",number>=17?"--wait":"enable","",0,false};
        replies[1]=(struct reply){number>=17?"nmcli":"connmanctl",number>=17?"--escape":"services",
            number==14?"*AR Żółć: dom wifi_1122_c5bbc3b3c582c4873a20646f6d_managed_psk\n":
            number==15?"*AO Other wifi_1122_6f74686572_managed_psk\n":
            number==16?"*A  Żółć: dom wifi_1122_c5bbc3b3c582c4873a20646f6d_managed_psk\n":
            number==17?"no:other\nyes:Żółć: dom\n":number==18?"no:Żółć: dom\n":"",0,false};
        expected_count=2;expected=number==14||number==17?LANG_RG_DONE:LANG_RG_FAILED;break;
    default:return 3;
    }
    if(number==19)power_message(bluetooth_state());
    else if(number>=13)wifi_connect(NULL);
    else if(number==4||number==5)bluetooth_power(number==4);
    else if(number==11)wifi_power(true);
    else if(number>=7&&number<=10)power_message(wifi_state());
    else power_message(bluetooth_state());
    printf("case=%d messages=%d result=%d expected=%d calls=%d expected_calls=%d failures=%d\n",number,messages,last_message,expected,calls,expected_count,failures);
    return messages==1&&last_message==expected&&calls==expected_count&&!failures&&power_events==(number==19)?0:1;
}
'''
        generated=cls.area/'actual-menu.c'
        generated.write_text(definitions+fixture+actual+main,encoding='utf-8')
        cls.executable=cls.area/'menu-tests'
        argv=['gcc','-std=c11','-O1','-g','-Wall','-Wextra','-Werror','-iquote',str(ROOT/'firmware/export'),str(generated),'-o',str(cls.executable)]
        result=subprocess.run(argv,capture_output=True,text=True,timeout=60)
        (cls.area/'compile.log').write_text(result.stdout+result.stderr)
        (cls.area/'sources.json').write_text(json.dumps({str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
             for p in (source,ROOT/'firmware/export/rg35xxh.h',Path(__file__),ROOT/'tools/tests/test_hiby_power_ui.py')},indent=2)+'\n')
        if result.returncode:raise AssertionError(result.stdout+result.stderr)

    def test_radio_service_state_transitions_and_failures(self):
        for number,name in enumerate(CASES):
            with self.subTest(case=name):
                result=subprocess.run([str(self.executable),str(number)],capture_output=True,text=True,timeout=5)
                (self.area/(name+'.log')).write_text(result.stdout+result.stderr)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)


if __name__=='__main__':unittest.main()
