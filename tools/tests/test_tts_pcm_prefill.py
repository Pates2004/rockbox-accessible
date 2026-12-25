"""Stream actual voice queue/mixer code through controlled DSP and DMA boundaries."""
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

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from project_materials import project_materials_root
from test_tts_coverage import extract_block
from test_sdl_audio_debug import guarded_block

ROOT=Path(__file__).resolve().parents[2]
FIXTURE=ROOT/'tools/tests/fixtures/tts_pcm_prefill_fixture.c'
NEGATIVE=ROOT/'tools/tests/fixtures/tts_pcm_before_prefill.c'


def build_headers(sources,negative=False):
    voice=sources['apps/voice_thread.c'];mixer=sources['firmware/pcm_mixer.c']
    header=sources['firmware/export/pcm_mixer.h']
    parts=[extract_block(header,sig)+';\n' for sig in
           ('enum pcm_mixer_channel\n','enum channel_status\n','struct mixer_play_cbs {','struct mixer_buffer_cbs {')]
    begin=mixer.index('static unsigned int mix_frame_size')
    end=mixer.index('/** Mixing routines, CPU optmized **/')
    parts += [mixer[begin:end],sources['firmware/asm/pcm-mixer.c'].replace('#include "dsp-util.h"','')]
    parts += [extract_block(sources['firmware/general.c'],sig) for sig in
              ('void ** find_array_ptr(', 'int remove_array_ptr(')]
    parts += ['static enum pcm_dma_status mixer_buffer_callback(enum pcm_dma_status status);\n']
    parts += [extract_block(mixer,sig) for sig in (
        'static void mixer_activate_channel(', 'static void mixer_deactivate_channel(',
        'static void channel_stopped(', 'static void mixer_pcm_callback(',
        'static inline void chan_call_buffer_hook(',
        'static enum pcm_dma_status MIXER_CALLBACK_ICODE\nmixer_buffer_callback(enum pcm_dma_status status)\n{',
        'static void mixer_start_pcm(', 'static  void mixer_handle_sampr_change(',
        'void mixer_channel_play_data(', 'void mixer_channel_play_pause(',
        'void mixer_channel_stop(', 'void mixer_channel_set_amplitude(',
        'enum channel_status mixer_channel_status(')]
    parts += ['#if CONFIG_PLATFORM & PLATFORM_HOSTED\n'+
              extract_block(mixer,'size_t mixer_get_frame_size(')+'#endif\n']
    mixer_header='\n'.join(parts)
    parts=[extract_block(voice,sig)+';\n' for sig in (
        'enum voice_thread_messages\n','struct voice_pcm_info\n',
        'struct voice_info\n','struct voice_thread_data\n')]
    parts += [extract_block(voice,'static struct voice_buf\n')+' *voice_buf;\n']
    for sig in ('static unsigned int voice_unplayed_frames(', 'static void voice_pcm_callback(',
                'static void voice_start_playback(', 'static void voice_stop_playback(',
                'static int16_t * voice_buf_get(', 'static void voice_buf_commit('):
        body=extract_block(voice,sig)
        if sig=='static void voice_start_playback(':
            pos=body.index('    mixer_channel_play_data(')
            body=body[:pos]+('    if (!starts)\n        first_queued = voice_unplayed_frames();\n'
                            '    ++starts;\n')+body[pos:]
        parts.append(body)
    parts += ['#if CONFIG_PLATFORM & PLATFORM_HOSTED\n'+
              extract_block(voice,'static void voice_commit_pending_pcm(')+
              extract_block(voice,'static bool voice_flush_pending_pcm(')+'#endif\n']
    parts += [NEGATIVE.read_text(encoding='utf-8') if negative else
              extract_block(voice,'static bool voice_process_pcm('),
              extract_block(voice,'bool voice_play_pcm('),
              '#if CONFIG_PLATFORM & PLATFORM_HOSTED\n'+
              extract_block(voice,'bool voice_flush_pcm(')+'#endif\n',
              extract_block(voice,'void voice_pause_pcm(')]
    voice_header='\n'.join(parts)
    messages=extract_block(voice,'case Q_VOICE_PLAY_PCM:')
    messages+='#if CONFIG_PLATFORM & PLATFORM_HOSTED\n'+extract_block(voice,'case Q_VOICE_FLUSH_PCM:')+'#endif\n'
    idle_start=voice.index('    case SYS_TIMEOUT:',voice.index('static enum voice_state voice_message(struct voice_thread_data *td)\n{'))
    idle=voice[idle_start:voice.index('    /* No default:',idle_start)]
    finish=guarded_block(sources['apps/tts.c'],'!voice_flush_pcm(expected)')
    return {'actual_mixer.h':mixer_header,'actual_voice.h':voice_header,
            'actual_pcm_messages.h':messages,'actual_voice_idle.h':idle,
            'actual_worker_finish.h':finish}


class TtsPcmPrefillTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.name=='posix':
            import resource
            resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        compiler=shlex.split(os.environ.get('CC','cc'))
        if not shutil.which(compiler[0]):
            raise unittest.SkipTest('Host C compiler required')
        cls.paths=('apps/voice_thread.c','apps/tts.c','firmware/pcm_mixer.c',
                   'firmware/asm/pcm-mixer.c','firmware/general.c','firmware/export/pcm_mixer.h')
        cls.sources={p:(ROOT/p).read_text(encoding='utf-8') for p in cls.paths}
        cls.directory=project_materials_root(ROOT)/'tts-pcm-prefill-tests'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        cls.directory.mkdir(parents=True)
        cls.records=[];cls.executables={}
        for name,hosted,frame,negative in (('hosted',1,1024,False),('native',0,256,False),
                                         ('old-hosted',1,1024,True),('hosted-asan',1,1024,False)):
            directory=cls.directory/name;directory.mkdir()
            for filename,text in build_headers(cls.sources,negative).items():
                (directory/filename).write_text(text,encoding='utf-8')
            executable=directory/'fixture'
            command=compiler+['-std=gnu11','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize='+('address,undefined' if name=='hosted-asan' else 'undefined'),
                '-fno-sanitize-recover=all','-fno-omit-frame-pointer',
                '-DCONFIG_PLATFORM='+str(hosted),'-DPLATFORM_HOSTED=1','-DMIX_FRAME_SAMPLES='+str(frame),
                '-I',str(directory),'-I',str(ROOT/'lib/espeak'),str(FIXTURE),'-o',str(executable)]
            result=subprocess.run(command,capture_output=True,text=True,timeout=30)
            (directory/'build.log').write_text(result.stdout+result.stderr,encoding='utf-8')
            (directory/'command.json').write_text(json.dumps(command)+'\n')
            if result.returncode:raise AssertionError(result.stderr)
            cls.executables[name]=executable

    @classmethod
    def tearDownClass(cls):
        report=dict(sources={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in cls.paths},
            fixture_sha256=hashlib.sha256(FIXTURE.read_bytes()).hexdigest(),
            negative_sha256=hashlib.sha256(NEGATIVE.read_bytes()).hexdigest(),runs=cls.records,
            scope='Actual voice queue/worker flush/mixer code with streaming sample-hold DSP and controlled DMA. No synthesis performance, SDL scheduling or physical output acceptance.')
        (cls.directory/'report.json').write_text(json.dumps(report,indent=2)+'\n')
        print('TTS prefill evidence:',cls.directory,flush=True)

    def run_case(self,mode='hosted',packet=441,count=22050,rate=44100,scenario='normal'):
        command=[str(self.executables[mode]),str(packet),str(count),str(rate),scenario]
        result=subprocess.run(command,capture_output=True,text=True,timeout=10)
        self.records.append(dict(mode=mode,argv=command[1:],exit=result.returncode,stdout=result.stdout,stderr=result.stderr))
        self.assertEqual(result.returncode,0,result.stderr)
        return json.loads(result.stdout)

    def test_continuous_hosted_output_across_packet_sizes_and_rates(self):
        for rate in (8000,16000,22050,44100,48000,88200,96000,192000):
            for packet in (1,17,320,441,1323,4096):
                with self.subTest(rate=rate,packet=packet):
                    result=self.run_case(packet=packet,rate=rate)
                    self.assertEqual(result['internal_silence_stereo_frames'],0)
                    self.assertEqual(result['starts'],1)

    def test_short_final_partial_frame_and_empty_utterance(self):
        for count in (0,1,7,100,320,441,1024,2205):
            for rate in (8000,44100,192000):
                with self.subTest(count=count,rate=rate):
                    self.assertEqual(self.run_case(packet=17,count=count,rate=rate)['internal_silence_stereo_frames'],0)

    def test_paused_short_utterance_flushes_and_resumes(self):
        self.assertEqual(self.run_case(count=441,scenario='pause')['internal_silence_stereo_frames'],0)

    def test_pending_private_pcm_survives_idle_timeouts(self):
        self.assertEqual(self.run_case(count=100,scenario='idle')['internal_silence_stereo_frames'],0)

    def test_cancel_discards_uncommitted_pcm(self):
        self.assertTrue(self.run_case(count=100,scenario='cancel')['cancelled'])

    def test_generation_change_suppresses_worker_flush(self):
        self.assertTrue(self.run_case(count=100,scenario='generation')['cancelled'])

    def test_worker_reports_a_failed_flush(self):
        self.assertTrue(self.run_case(count=100,scenario='flush-failure')['flush_failed'])

    def test_synthesis_error_still_releases_existing_partial_audio(self):
        result=self.run_case(count=100,scenario='synthesis-error')
        self.assertEqual(result['voiced_stereo_frames'],200)
        self.assertEqual(result['internal_silence_stereo_frames'],0)

    def test_output_rate_change_preserves_pending_samples_and_their_rate(self):
        result=self.run_case(count=100,scenario='rate-change')
        self.assertEqual(result['voiced_stereo_frames'],417)
        self.assertEqual(result['internal_silence_stereo_frames'],0)

    def test_input_rate_change_preserves_already_converted_samples(self):
        result=self.run_case(count=100,scenario='input-change')
        self.assertEqual(result['voiced_stereo_frames'],475)
        self.assertEqual(result['internal_silence_stereo_frames'],0)

    def test_native_default_pipeline_keeps_its_behavior(self):
        for rate in (44100,48000):
            self.assertEqual(self.run_case(mode='native',rate=rate)['internal_silence_stereo_frames'],0)

    def test_old_function_reproduces_interior_silence(self):
        result=self.run_case(mode='old-hosted',count=4096)
        self.assertEqual(result['voiced_stereo_frames'],8192)
        self.assertEqual(result['internal_silence_stereo_frames'],1408)

    def test_address_sanitizer_pool_stress(self):
        for rate in (8000,44100,192000):
            with self.subTest(rate=rate):
                self.assertEqual(self.run_case(mode='hosted-asan',packet=17,rate=rate)['internal_silence_stereo_frames'],0)


if __name__=='__main__':
    unittest.main(verbosity=2)
