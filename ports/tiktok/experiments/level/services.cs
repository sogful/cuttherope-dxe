using System;
using System.Collections.Generic;
using System.IO;
using System.Runtime.InteropServices.JavaScript;

using CutTheRopeDX.Framework.Core;
using CutTheRopeDX.Framework.Platform;

internal static partial class imports
{
    [JSImport("contentlength", "ctrdxhost")]
    internal static partial int contentlength(string name);

    [JSImport("contentcopy", "ctrdxhost")]
    internal static partial int contentcopy(string name, [JSMarshalAs<JSType.MemoryView>] Span<byte> destination);

    [JSImport("read", "ctrdxhost")]
    internal static partial string read(string name);

    [JSImport("write", "ctrdxhost")]
    internal static partial void write(string name, string value);

    [JSImport("slots", "ctrdxhost")]
    internal static partial string[] slots();

    [JSImport("ratio", "ctrdxhost")]
    internal static partial float ratio();

    [JSImport("audio", "ctrdxhost")]
    internal static partial double audio(int handle, string operation, string path, double value);
}

/*//////////////////////////////////////////////////////////////////////*/

internal sealed class contentstore : IContentStore
{
    public byte[] Read(string path)
    {
        var name = path.Replace('\\', '/');
        if (name.StartsWith("content/", StringComparison.Ordinal))
        {
            name = name["content/".Length..];
        }
        var length = imports.contentlength(name);
        if (length <= 0)
        {
            throw new FileNotFoundException("Unpackaged TikTok content: " + name, name);
        }
        var bytes = new byte[length];
        if (imports.contentcopy(name, bytes) != length)
        {
            throw new IOException("Content byte count changed: " + name);
        }
        return bytes;
    }
}

internal sealed class preferences : IPreferenceStore
{
    public string Read(string name) => imports.read(name);
    public void Write(string name, string contents) => imports.write(name, contents);
    public IEnumerable<string> EnumerateBoxSlots() => imports.slots();
}

internal sealed class hostapp : IHostApp
{
    public float gameplaywidth => 960f;
    public bool CanExit => false;
    public string LevelEditorUrl => null;
    public string CustomLevelExitLabelKey => "EXIT";
    public void Exit() { }
    public bool IsKeyPressed(KeyCode key) => false;
    public void DrawMovie() { }
    public void OpenUrl(string url) => Console.WriteLine("ctrdx-host-url: " + url);
}
