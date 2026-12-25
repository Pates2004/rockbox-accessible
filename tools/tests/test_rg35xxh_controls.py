"""Run the actual target backend with SDL's isolated virtual game controller."""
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

CASES = r'''
#include <assert.h>
#include <stdio.h>
static SDL_Joystick *virtual_joystick;
static void sample(void)
{
    SDL_JoystickUpdate();
    SDL_Event event = {0}; event.type = SDL_CONTROLLERAXISMOTION;
    rg35xxh_controller_event(&event);
}
static void axes(int lx, int ly, int rx, int ry)
{
    assert(!SDL_JoystickSetVirtualAxis(virtual_joystick, SDL_CONTROLLER_AXIS_LEFTX, lx));
    assert(!SDL_JoystickSetVirtualAxis(virtual_joystick, SDL_CONTROLLER_AXIS_LEFTY, ly));
    assert(!SDL_JoystickSetVirtualAxis(virtual_joystick, SDL_CONTROLLER_AXIS_RIGHTX, rx));
    assert(!SDL_JoystickSetVirtualAxis(virtual_joystick, SDL_CONTROLLER_AXIS_RIGHTY, ry));
    sample();
}
int main(void)
{
    assert(!SDL_Init(SDL_INIT_GAMECONTROLLER));
    int device = SDL_JoystickAttachVirtual(SDL_JOYSTICK_TYPE_GAMECONTROLLER, SDL_CONTROLLER_AXIS_MAX,
                                         SDL_CONTROLLER_BUTTON_MAX, 0);
    assert(device >= 0 && SDL_IsGameController(device));
    virtual_joystick = SDL_JoystickOpen(device); assert(virtual_joystick);
    rg35xxh_controller_init();
    axes(0,0,0,0); assert(!button_read_auxiliary());
    const int directions[][2] = {{0,-24000},{0,24000},{-24000,0},{24000,0}};
    for (int i=0; i<4; ++i)
    {
        axes(0,0,0,0);
        axes(directions[i][0],directions[i][1],directions[3-i][0],directions[3-i][1]);
        assert(button_read_auxiliary() == ((1u<<(RG35XXH_AUX_LEFT_UP+i)) | (1u<<(RG35XXH_AUX_RIGHT_UP+3-i))));
        assert(!(rg35xxh_controller_buttons() & (BUTTON_UP|BUTTON_DOWN|BUTTON_LEFT|BUTTON_RIGHT)));
    }
    axes(0,0,0,0); axes(15000,0,0,0); assert(!button_read_auxiliary());
    axes(17000,0,0,0); assert(button_read_auxiliary() == (1u<<RG35XXH_AUX_LEFT_RIGHT));
    axes(13000,0,0,0); assert(button_read_auxiliary());
    axes(11000,0,0,0); assert(!button_read_auxiliary());
    axes(22000,21000,0,0); assert(button_read_auxiliary() == (1u<<RG35XXH_AUX_LEFT_RIGHT));
    axes(21000,22000,0,0); assert(button_read_auxiliary() == (1u<<RG35XXH_AUX_LEFT_RIGHT));
    axes(18000,23000,0,0); assert(button_read_auxiliary() == (1u<<RG35XXH_AUX_LEFT_DOWN));
    axes(0,0,0,0);
    SDL_JoystickSetVirtualButton(virtual_joystick,SDL_CONTROLLER_BUTTON_LEFTSTICK,1);
    SDL_JoystickSetVirtualButton(virtual_joystick,SDL_CONTROLLER_BUTTON_RIGHTSTICK,1);
    SDL_JoystickSetVirtualButton(virtual_joystick,SDL_CONTROLLER_BUTTON_GUIDE,1);
    SDL_JoystickSetVirtualButton(virtual_joystick,SDL_CONTROLLER_BUTTON_BACK,1); sample();
    assert(button_read_auxiliary() == ((1u<<RG35XXH_AUX_LEFT_CLICK)|(1u<<RG35XXH_AUX_RIGHT_CLICK)|(1u<<RG35XXH_AUX_GUIDE)));
    assert(rg35xxh_controller_buttons() & BUTTON_SELECT);
    for (int key=SDLK_F1; key<=SDLK_F11; ++key)
    {
        rg35xxh_controller_release_keys();
        assert(rg35xxh_controller_key(key,true));
        assert(button_read_auxiliary());
        assert(rg35xxh_controller_key(key,false));
    }
    assert(!rg35xxh_controller_key(SDLK_f,true));
    assert(key_to_button(SDLK_f) == BUTTON_SELECT);
    assert(rg35xxh_controller_key(SDLK_VOLUMEUP,true));
    assert((rg35xxh_controller_buttons() & (BUTTON_VOL_UP|BUTTON_VOL_DOWN)) == BUTTON_VOL_UP);
    assert(rg35xxh_controller_key(SDLK_VOLUMEDOWN,true));
    assert((rg35xxh_controller_buttons() & (BUTTON_VOL_UP|BUTTON_VOL_DOWN)) == (BUTTON_VOL_UP|BUTTON_VOL_DOWN));
    assert(rg35xxh_controller_key(SDLK_VOLUMEUP,false));
    assert((rg35xxh_controller_buttons() & (BUTTON_VOL_UP|BUTTON_VOL_DOWN)) == BUTTON_VOL_DOWN);
    assert(key_to_button(SDLK_PLUS) == BUTTON_VOL_UP && key_to_button(SDLK_MINUS) == BUTTON_VOL_DOWN);
    rg35xxh_controller_release_keys();
    assert(!(rg35xxh_controller_buttons() & (BUTTON_VOL_UP|BUTTON_VOL_DOWN)));
    rg35xxh_controller_key(SDLK_F1,true);
    rg35xxh_controller_close(); assert(!button_read_auxiliary() && !rg35xxh_controller_buttons());
    SDL_JoystickClose(virtual_joystick);
    SDL_JoystickDetachVirtual(device);
    SDL_Quit(); puts("PASS: independent sticks, clicks, Guide, hysteresis, keys and close");
    return 0;
}
'''


@unittest.skipUnless(os.name == 'posix' and shutil.which('sdl2-config'), 'Requires WSL SDL2 development headers')
class ControllerTests(unittest.TestCase):
    def test_virtual_controller_uses_actual_target_backend(self):
        self.run_backend(CASES)

    def test_simulator_volume_keys_remain_separate_from_function_and_release_cleanly(self):
        self.run_backend(r'''
int main(void)
{
    rg35xxh_controller_init();
    assert(!rg35xxh_controller_buttons());
    assert(rg35xxh_controller_key(SDLK_VOLUMEUP,true));
    assert(rg35xxh_controller_buttons() == BUTTON_VOL_UP);
    assert(rg35xxh_controller_key(SDLK_VOLUMEDOWN,true));
    assert(rg35xxh_controller_buttons() == (BUTTON_VOL_UP|BUTTON_VOL_DOWN));
    assert(rg35xxh_controller_key(SDLK_F11,true));
    assert(button_read_auxiliary() == (1u << RG35XXH_AUX_GUIDE));
    assert(rg35xxh_controller_key(SDLK_VOLUMEUP,false));
    assert(rg35xxh_controller_buttons() == BUTTON_VOL_DOWN);
    assert(key_to_button(SDLK_PLUS) == BUTTON_VOL_UP);
    assert(key_to_button(SDLK_MINUS) == BUTTON_VOL_DOWN);
    rg35xxh_controller_release_keys();
    assert(!button_read_auxiliary() && !rg35xxh_controller_buttons());
    rg35xxh_controller_close();
    return 0;
}
''', '#define SIMULATOR\n#define RG35XXH\n#include <assert.h>\n')

    def run_backend(self, cases, definitions=''):
        area = project_materials_root(ROOT) / 'controls-20261210' / ('controller-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
        area.mkdir(parents=True)
        target = ROOT / 'firmware/target/hosted/sdl/rg35xxh'
        (area/'config.h').write_text('/* Target backend has no additional config dependencies. */\n')
        (area/'button.h').write_text('#include <stdbool.h>\n#define BUTTON_NONE 0\n#include "button-target.h"\n')
        unit = area/'controller.c'
        unit.write_text(definitions+'#include "'+(target/'button-target.c').as_posix()+'"\n'+cases)
        flags = shlex.split(subprocess.check_output(['sdl2-config','--cflags','--libs'],text=True))
        command = ['gcc','-std=c99','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined', '-fno-sanitize-recover=all',
                   '-I'+str(area),'-I'+str(target),str(unit),'-o',str(area/'controller'),*flags]
        result = subprocess.run(command,capture_output=True,text=True,timeout=60)
        (area/'compile.log').write_text(shlex.join(command)+'\n'+result.stdout+result.stderr)
        self.assertEqual(result.returncode,0,result.stderr)
        result = subprocess.run([str(area/'controller')],env=dict(os.environ,SDL_VIDEODRIVER='dummy'),capture_output=True,text=True,timeout=30)
        (area/'run.log').write_text(result.stdout+result.stderr)
        (area/'result.json').write_text(json.dumps(dict(exit=result.returncode,sources={name:hashlib.sha256((target/name).read_bytes()).hexdigest() for name in ('button-target.c','button-target.h','volume-keys.h')},scope='Actual SDL virtual device or simulator C target; no physical controller acceptance'),indent=2)+'\n')
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)


if __name__ == '__main__': unittest.main()
