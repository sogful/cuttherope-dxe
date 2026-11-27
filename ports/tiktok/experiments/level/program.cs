using System;
using System.Collections.Generic;
using System.Numerics;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.JavaScript;
using System.Runtime.Versioning;
using System.Text.Json;

using CutTheRopeDX;
using CutTheRopeDX.Browser;
using CutTheRopeDX.Commons;
using CutTheRopeDX.Framework;
using CutTheRopeDX.Framework.Core;
using CutTheRopeDX.Framework.Platform;
using CutTheRopeDX.GameMain;
using CutTheRopeDX.Helpers;
using CutTheRopeDX.Rendering.Skia;

[assembly: SupportedOSPlatform("browser")]

probe.boot();

/*//////////////////////////////////////////////////////////////////////*/

public static partial class probe
{
    private static SkiaSurface surface;
    private static viewport layout;
    private static readonly HashSet<int> contacts = [];
    private static double previous;
    private static double accumulator;
    private static bool active = true;
    private static readonly Queue<TouchLocation> touches = new();

    [JSExport]
    public static int add(int left, int right) => left + right;

    internal static void boot()
    {
        if (creategraphics() == 0)
        {
            throw new InvalidOperationException("Native WebGL context registration failed");
        }
        surface = new SkiaSurface(0, graphicswidth(), graphicsheight());
        layout = viewport.fit(surface.Width, surface.Height);
        PlatformServices.Content = new contentstore();
        PlatformServices.Preferences = new preferences();
        PlatformServices.Host = new hostapp();
        PlatformServices.Render = new SkiaRenderBackend(surface);
        var assets = new BrowserAssetPlatform(surface);
        CtrBootstrap.Initialize(assets, new audio(), layout.width, layout.height,
            Language.LANGEN, imports.ratio());
        var root = (CTRRootController)Application.SharedRootController();
        var resources = Application.SharedResourceMgr();
        resources.resourcesDelegate = new loading();
        resources.InitLoading();
        using var manifest = JsonDocument.Parse(PlatformServices.Content.Read("levelresources.json"));
        var names = new List<string>();
        foreach (var name in manifest.RootElement.GetProperty("selected").EnumerateArray())
        {
            names.Add(name.GetString());
        }
        resources.LoadPack([.. names]);
        resources.LoadImmediately();
        root.SetBox(0);
        root.SetPack(0);
        root.SetLevel(0);
        root.SetPicker(false);
        root.SetMap(ContentPaths.LoadXml("maps/1_1.xml"));
        root.SetMapName("maps/1_1.xml");
        root.activeChildID = -1;
        root.DeleteChild(0);
        root.AddChildwithID(new LoadingController(root), 2);
        root.AddChildwithID(new GameController(root), 3);
        root.ActivateChild(3);
        Console.WriteLine("ctrdx-level: booted original 1_1.xml; gameplay acceptance pending");
    }

    [JSExport]
    public static void frame(double timestamp)
    {
        if (!active)
        {
            previous = 0;
            return;
        }
        const double step = 1.0 / 60.0;
        var elapsed = previous == 0 ? step : Math.Max(0, (timestamp - previous) / 1000.0);
        previous = timestamp;
        accumulator += Math.Min(elapsed, step * 5);
        while (accumulator >= step)
        {
            while (touches.TryDequeue(out var touch))
            {
                CtrRenderer.Java_com_zeptolab_ctr_CtrRenderer_nativeTouchProcess([touch]);
            }
            CtrRenderer.Update();
            Preferences.Update();
            accumulator -= step;
        }
        PlatformServices.Render.BeginFrame();
        CtrRenderer.OnDrawFrame();
        PlatformServices.Render.EndFrame();
        surface.Canvas.Save();
        try
        {
            surface.Canvas.Translate(0, layout.top);
            PlatformServices.Render.CopyFromRenderTargetToScreen();
        }
        finally
        {
            surface.Canvas.Restore();
        }
        surface.Flush();
    }

    [JSExport]
    public static void touch(int id, int phase, double x, double y)
    {
        var state = (TouchLocationState)phase;
        if (state == TouchLocationState.Pressed)
        {
            if (!layout.contains(x, y)) return;
            contacts.Add(id);
        }
        else if (!contacts.Contains(id))
        {
            return;
        }
        if (state == TouchLocationState.Released) contacts.Remove(id);
        var viewport = ScreenPresentation.Instance.Snapshot.RenderViewport;
        touches.Enqueue(new TouchLocation(id, state,
            new Vector2((float)x - viewport.x, (float)y - layout.top - viewport.y)));
    }

    [JSExport]
    public static int viewtop() => layout.top;

    [JSExport]
    public static int viewheight() => layout.height;

    [JSExport]
    public static void visibility(bool visible)
    {
        if (visible == active)
        {
            return;
        }
        active = visible;
        previous = 0;
        accumulator = 0;
        while (touches.TryDequeue(out var touch))
        {
            CtrRenderer.Java_com_zeptolab_ctr_CtrRenderer_nativeTouchProcess([touch]);
        }
        if (visible)
        {
            CtrRenderer.Java_com_zeptolab_ctr_CtrRenderer_nativeResume();
        }
        else
        {
            CtrRenderer.Java_com_zeptolab_ctr_CtrRenderer_nativePause();
            Preferences.Update(force: true);
            surface.PurgeGpuResources();
        }
    }

    [LibraryImport("graphicshost", EntryPoint = "creategraphics")]
    private static partial int creategraphics();

    [LibraryImport("graphicshost", EntryPoint = "graphicswidth")]
    private static partial int graphicswidth();

    [LibraryImport("graphicshost", EntryPoint = "graphicsheight")]
    private static partial int graphicsheight();

    private sealed class loading : IResourceMgrDelegate
    {
        public void AllResourcesLoaded() { }
    }
}
