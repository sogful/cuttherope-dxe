using System;
using System.Collections.Generic;

using CutTheRopeDX.Framework.Media;

internal sealed class audio : IAudioBackend
{
    private readonly Dictionary<string, track> tracks = new(StringComparer.Ordinal);
    private track current;

    public ISoundEffect LoadSound(string path) => new effect(path);

    public IMusicTrack LoadMusic(string path)
    {
        if (!tracks.TryGetValue(path, out var found))
        {
            found = new track(path);
            tracks.Add(path, found);
        }
        return found;
    }

    public void PlayMusic(IMusicTrack music, bool repeating)
    {
        StopMusic();
        current = (track)music;
        current.voice.IsLooped = repeating;
        current.voice.Play();
    }

    public void StopMusic() => current?.voice.Stop();
    public void PauseMusic() => current?.voice.Pause();
    public void ResumeMusic() => current?.voice.Resume();
    public AudioPlaybackState MusicState => current?.voice.State ?? AudioPlaybackState.Stopped;

    /*//////////////////////////////////////////////////////////////////////*/

    private sealed class effect(string path) : ISoundEffect
    {
        public ISoundInstance CreateInstance() => new voice(path);
        public void Dispose() { }
    }

    private sealed class track(string path) : IMusicTrack
    {
        internal readonly voice voice = new(path);
        public TimeSpan Duration => TimeSpan.FromSeconds(voice.call("duration"));
    }

    private sealed class voice : ISoundInstance
    {
        private readonly int handle;
        private bool destroyed;
        private bool loop;
        private float volume = 1;

        internal voice(string path)
        {
            handle = (int)imports.audio(0, "create", path, 0);
        }

        internal double call(string operation, double value = 0)
        {
            ObjectDisposedException.ThrowIf(destroyed, this);
            return imports.audio(handle, operation, "", value);
        }

        public void Play() => call("play");
        public void Stop() => call("stop");
        public void Pause() => call("pause");
        public void Resume() => call("play");
        public bool IsLooped
        {
            get => loop;
            set { call("loop", value ? 1 : 0); loop = value; }
        }
        public float Volume
        {
            get => volume;
            set { call("volume", value); volume = value; }
        }
        public AudioPlaybackState State => destroyed ? AudioPlaybackState.Stopped : (AudioPlaybackState)call("state");
        public void Dispose()
        {
            if (!destroyed)
            {
                call("destroy");
                destroyed = true;
            }
        }
    }
}
