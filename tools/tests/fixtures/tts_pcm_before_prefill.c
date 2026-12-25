/* Negative control: voice_process_pcm before hosted prefill, source0eeaa5d2.
 * Copyright (C) 2007 Michael Sevakis; Rockbox Accessible modifications.
 * SPDX-License-Identifier: GPL-2.0-or-later
 */
static bool voice_process_pcm(struct voice_thread_data *td,
                              const struct voice_pcm_info *pcm)
{
    if (voice_pcm_interrupted(pcm->generation))
        return false;

    unsigned int output_rate = mixer_get_frequency();

    if (output_rate == 0)
        return false;

    uint64_t resample_step = ((uint64_t)pcm->sample_rate << 16) / output_rate;
    if (resample_step == 0 || resample_step > INT32_MAX)
        return false;

    mixer_channel_set_amplitude(PCM_MIXER_CHAN_VOICE, MIX_AMP_UNITY);
    trigger_cpu_boost();

    if (output_rate != (unsigned int)dsp_configure(td->dsp, DSP_GET_OUT_FREQUENCY, 0))
        dsp_configure(td->dsp, DSP_SET_OUT_FREQUENCY, output_rate);

    if (quiet_counter <= 0)
    {
        voice_playing = true;
        bool audible = !voice_pcm_paused;
        send_event(VOICE_EVENT_IS_PLAYING, &audible);
    }

    quiet_counter = QUIET_COUNT;

    if (td->pcm_sample_rate != pcm->sample_rate)
    {
        dsp_configure(td->dsp, DSP_FLUSH, 0);
        dsp_configure(td->dsp, DSP_SET_FREQUENCY, pcm->sample_rate);
        td->pcm_sample_rate = pcm->sample_rate;
    }

    const int16_t *samples = pcm->samples;
    size_t remaining = pcm->count;
    td->src.remcount = 0;

    while (1)
    {
        if (voice_pcm_interrupted(pcm->generation))
        {
            td->src.remcount = 0;
            return false;
        }

        struct dsp_buffer dst;
        if ((dst.p16out = voice_buf_get()) == NULL)
        {
            sleep(0);
            continue;
        }

        if (td->src.remcount == 0 && remaining > 0)
        {
            int count = MIN(remaining, (size_t)VOICE_FRAME_COUNT);
            memcpy(voice_buf->spx_outbuf, samples, count * sizeof (*samples));
            samples += count;
            remaining -= count;
            td->src.remcount = count;
            td->src.pin[0] = voice_buf->spx_outbuf;
            td->src.pin[1] = voice_buf->spx_outbuf;
            td->src.proc_mask = 0;
        }

        dst.remcount = 0;
        dst.bufcount = VOICE_PCM_FRAME_COUNT;

        td->dst = &dst;
        dsp_process(td->dsp, &td->src, &dst, true);
        td->dst = NULL;

        pcm_play_lock();
        voice_buf_commit(dst.remcount);
        voice_start_playback();
        pcm_play_unlock();

        if (remaining == 0 && td->src.remcount == 0 && dst.bufcount > 0)
            return !voice_pcm_interrupted(pcm->generation);

        yield();
    }
}
