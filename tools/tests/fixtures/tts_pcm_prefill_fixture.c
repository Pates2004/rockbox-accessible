/* Actual queue/mixer functions are injected by test_tts_pcm_prefill.py.
 * The DSP is a controlled, streaming sample-hold converter. No audio device
 * is opened; these observations do not measure native synthesis performance.
 * SPDX-License-Identifier: GPL-2.0-or-later
 */
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>
#include "rb_espeak.h"
#define HAVE_ESPEAK
#define PLAY_SAMPR_MAX 192000
#define HW_HAVE_192
#define VOICE_FRAMES 4
#define VOICE_FRAME_COUNT 320
#define VOICE_SAMPLE_RATE 16000
#define VOICE_PCM_FRAME_COUNT ((PLAY_SAMPR_MAX*VOICE_FRAME_COUNT+VOICE_SAMPLE_RATE)/VOICE_SAMPLE_RATE)
#define MIX_AMP_UNITY 0x10000
#define MIX_AMP_MUTE 0
#define FORCE_INLINE inline
#define MIXER_CALLBACK_ICODE
#define DOWNMIX_BUF_IBSS
#define MEM_ALIGN_ATTR
#define IBSS_ATTR
#define QUIET_COUNT 3
#define VOICE_EVENT_IS_PLAYING 1
#define FRAME_BOUNDARY_MARKERS 0
#define LOGFQUEUE(...) do {} while(0)
#define SYS_TIMEOUT 100
#define SAMPR_48 48000
#define SAMPR_96 96000
#define MIN(a,b) ((a)<(b)?(a):(b))
#define LIKELY(x) (x)
#define UNLIKELY(x) (x)
#define ALIGN_AUDIOBUF(start,size) do {} while(0)
#define CHECK(x) do { if (!(x)) { fprintf(stderr,"line %d: %s\n",__LINE__,#x); exit(1); } } while(0)
enum pcm_dma_status { PCM_DMAST_OK, PCM_DMAST_STARTED };
struct queue_event { long id; intptr_t data; };
struct event_queue { int unused; };
typedef struct { int unused; } SpeexBits;
typedef int16_t spx_int16_t;
typedef void (*voice_play_callback_t)(const void **,size_t *);
struct dsp_buffer { int remcount,bufcount; const int16_t *pin[2]; int16_t *p16out; unsigned proc_mask; };
enum {DSP_GET_OUT_FREQUENCY,DSP_SET_OUT_FREQUENCY,DSP_FLUSH,DSP_SET_FREQUENCY};
static bool voice_pcm_paused,voice_playing,playing,interrupted;
#if CONFIG_PLATFORM & PLATFORM_HOSTED
static bool voice_pcm_buffering;
#endif
static uint64_t voice_pcm_elapsed_us;
static int quiet_counter;
static unsigned lock_depth,starts,first_queued,queue_calls;
static unsigned output_rate=44100,input_rate=22050;
static uint64_t resample_phase;
static unsigned repeats;
static int16_t repeated_sample;
static int16_t captured[1000000];
static size_t captured_samples;
static const void *initial_buffer;
static size_t initial_bytes;
static void (*dma_get_more)(const void **,size_t *);
static enum pcm_dma_status (*dma_status)(enum pcm_dma_status);
static struct event_queue voice_queue;
static unsigned voice_thread_id=1;
static intptr_t reply;
static void consume(void);
static intptr_t queue_send(struct event_queue *,long,intptr_t);
static inline int16_t clip_sample_16(int32_t value)
{ return value>32767?32767:value<-32768?-32768:value; }
static unsigned pcm_get_frequency(void) { return output_rate; }
static unsigned mixer_get_frequency(void) { return output_rate; }
static bool pcm_is_playing(void) { return playing; }
static void pcm_play_lock(void) { ++lock_depth; }
static void pcm_play_unlock(void) { CHECK(lock_depth); --lock_depth; }
static void capture(const void *p,size_t bytes)
{
    CHECK(bytes%4==0 && captured_samples+bytes/2<sizeof(captured)/sizeof(captured[0]));
    memcpy(captured+captured_samples,p,bytes); captured_samples+=bytes/2;
}
static void pcm_play_data(void (*get)(const void **,size_t *),
       enum pcm_dma_status (*status)(enum pcm_dma_status),const void *p,size_t n)
{
    dma_get_more=get; dma_status=status; playing=true;
    initial_buffer=p; initial_bytes=n;
}
static bool voice_pcm_interrupted(uint32_t generation)
{ (void)generation; return interrupted; }
static inline bool tts_request_cancelled(uint32_t generation)
{ (void)generation; return interrupted; }
static void trigger_cpu_boost(void) {}
static void cancel_cpu_boost(void) {}
static void tts_voice_output_finished(void) {}
static void send_event(int event,const bool *value) { (void)event; (void)value; }
static intptr_t dsp_configure(void *dsp,int op,intptr_t value)
{
    (void)dsp;
    if(op==DSP_GET_OUT_FREQUENCY) return output_rate;
    if(op==DSP_SET_FREQUENCY) input_rate=(unsigned)value;
    if(op==DSP_FLUSH) { resample_phase=0; repeats=0; }
    return 0;
}
static void dsp_process(void *dsp,struct dsp_buffer *src,struct dsp_buffer *dst,bool enabled)
{
    (void)dsp; CHECK(enabled);
    while(dst->bufcount>0)
    {
        if(repeats)
        {
            dst->p16out[2*dst->remcount]=repeated_sample;
            dst->p16out[2*dst->remcount+1]=repeated_sample;
            ++dst->remcount; --dst->bufcount; --repeats;
        }
        else if(src->remcount)
        {
            repeated_sample=*src->pin[0];
            ++src->pin[0]; ++src->pin[1]; --src->remcount;
            resample_phase+=output_rate;
            repeats=(unsigned)(resample_phase/input_rate);
            resample_phase%=input_rate;
        }
        else break;
    }
}
static void sleep(int ticks) { CHECK(ticks==0); consume(); }
static void yield(void) {}
#include "actual_mixer.h"
#include "actual_voice.h"
static struct voice_buf storage;
static struct voice_thread_data data;
static void queue_reply(struct event_queue *queue,intptr_t value)
{ CHECK(queue==&voice_queue); reply=value; }
static intptr_t queue_send(struct event_queue *queue,long id,intptr_t value)
{
    CHECK(queue==&voice_queue); ++queue_calls;
    struct voice_thread_data *td=&data;
    td->ev.id=id; td->ev.data=value; reply=-1;
    switch(id)
    {
#include "actual_pcm_messages.h"
        default: CHECK(false);
    }
    CHECK(reply!=-1); return reply;
}
static int finish(uint32_t expected,int result)
{
#include "actual_worker_finish.h"
#if !(CONFIG_PLATFORM & PLATFORM_HOSTED)
    (void)expected; voice_start_playback();
#endif
    return result;
}
static void run_idle(struct voice_thread_data *td)
{
    td->ev.id=SYS_TIMEOUT;
    switch(td->ev.id)
    {
#include "actual_voice_idle.h"
    }
}
static void consume(void)
{
    CHECK(playing && dma_get_more && dma_status);
    /* A first DMA buffer is supplied by pcm_play_data. Do not fetch a second
     * one or report its completion before consuming that initial buffer. */
    if(initial_buffer)
    {
        capture(initial_buffer,initial_bytes); initial_buffer=NULL; return;
    }
    const void *p=NULL; size_t n=0;
    dma_get_more(&p,&n); CHECK(p && n); capture(p,n);
    dma_status(PCM_DMAST_STARTED);
}
static void drain(void)
{
    if(!playing) return;
    unsigned budget=10000;
    while(voice_unplayed_frames() || channels[PCM_MIXER_CHAN_VOICE].status==CHANNEL_PLAYING)
    { CHECK(budget--); consume(); }
    for(unsigned i=0;i<3;i++) consume();
}
int main(int argc,char **argv)
{
    CHECK(argc==5);
    unsigned packet=(unsigned)atoi(argv[1]),count=(unsigned)atoi(argv[2]);
    output_rate=(unsigned)atoi(argv[3]); const char *scenario=argv[4];
    CHECK(packet>0 && count<=50000 && output_rate>0);
    voice_buf=&storage; voice_buf->td=&data;
    mixer_handle_sampr_change(output_rate);
    for(unsigned i=0;i<PCM_MIXER_NUM_CHANNELS;i++) channels[i].amplitude=MIX_AMP_UNITY;
    int16_t input[50000]; for(unsigned i=0;i<count;i++) input[i]=1234;
    unsigned calls=queue_calls;
    CHECK(voice_play_pcm(NULL,0,22050,1) && queue_calls==calls);
    bool pause=!strcmp(scenario,"pause");
    if(pause) voice_pause_pcm(true);
    for(unsigned offset=0;offset<count;)
    {
        unsigned take=MIN(packet,count-offset);
        CHECK(voice_play_pcm(input+offset,take,22050,1)); offset+=take;
    }
    uint64_t expected_frames=(uint64_t)count*output_rate/22050;
#if CONFIG_PLATFORM & PLATFORM_HOSTED
    if(!strcmp(scenario,"rate-change"))
    {
        CHECK(output_rate==44100 && data.pcm_pending_count>0);
        output_rate=48000; mixer_handle_sampr_change(output_rate);
        CHECK(voice_play_pcm(input,count,22050,1));
        expected_frames+=(uint64_t)count*output_rate/22050;
        CHECK(voice_buf->frames[0].frequency==44100);
    }
    if(!strcmp(scenario,"input-change"))
    {
        CHECK(output_rate==44100 && data.pcm_pending_count>0);
        CHECK(voice_play_pcm(input,count,16000,1));
        expected_frames+=(uint64_t)count*output_rate/16000;
    }
    if(!strcmp(scenario,"idle"))
    {
        CHECK(data.pcm_pending_count>0 && voice_unplayed_frames()==0);
        for(unsigned i=0;i<5;i++) run_idle(&data);
        CHECK(data.pcm_pending_count>0 && quiet_counter==QUIET_COUNT);
    }
    if(!strcmp(scenario,"cancel") || !strcmp(scenario,"generation"))
    {
        interrupted=true;
        if(!strcmp(scenario,"cancel")) CHECK(!voice_flush_pending_pcm(&data,1));
        else
        {
            calls=queue_calls;
            CHECK(finish(1,RB_ESPEAK_OK)==RB_ESPEAK_OK && queue_calls==calls);
        }
        voice_stop_playback();
        CHECK(data.pcm_pending_count==0 && voice_unplayed_frames()==0 && !voice_pcm_buffering);
        CHECK(lock_depth==0); puts("{\"cancelled\":true}"); return 0;
    }
    if(!strcmp(scenario,"flush-failure"))
    {
        voice_thread_id=0;
        CHECK(finish(1,RB_ESPEAK_OK)==RB_ESPEAK_ERROR);
        voice_stop_playback();
        CHECK(lock_depth==0); puts("{\"flush_failed\":true}"); return 0;
    }
#else
    if(!strcmp(scenario,"idle")) run_idle(&data);
#endif
    int expected_result=!strcmp(scenario,"synthesis-error")?RB_ESPEAK_ERROR:RB_ESPEAK_OK;
    int result=finish(1,expected_result); CHECK(result==expected_result);
    if(pause)
    {
        CHECK(starts==0 && captured_samples==0);
        voice_pause_pcm(false);
    }
    drain();
    voice_stop_playback();
    size_t first=captured_samples,last=0,zeros=0,voiced=0;
    for(size_t i=0;i<captured_samples;i++) if(captured[i])
    { if(first==captured_samples) first=i; last=i; ++voiced; CHECK(captured[i]==1234); }
    if(voiced) for(size_t i=first;i<=last;i++) if(!captured[i]) ++zeros;
    CHECK(lock_depth==0 && voiced/2==expected_frames);
    printf("{\"first_queued_frames\":%u,\"starts\":%u,\"voiced_stereo_frames\":%zu,\"internal_silence_stereo_frames\":%zu}\n",
           first_queued,starts,voiced/2,zeros/2);
    return 0;
}
