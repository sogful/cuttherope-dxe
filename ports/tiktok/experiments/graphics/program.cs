using System;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.JavaScript;
using System.Runtime.Versioning;
using System.Text.Json;

using CutTheRopeDX.Browser;

using SkiaSharp;

[assembly: SupportedOSPlatform("browser")]

if (probe.creategraphics() == 0)
{
    throw new InvalidOperationException("Native WebGL 2 context registration failed");
}
using var surface = new SkiaSurface(0, probe.graphicswidth(), probe.graphicsheight());
var canvas = surface.Canvas;
canvas.Clear(new SKColor(21, 25, 31));
using var paint = new SKPaint {IsAntialias = true, Color = new SKColor(226, 70, 63)};
canvas.DrawRect(0, 0, 60, 60, paint);
var assembly = Assembly.GetExecutingAssembly();
using var spritestream = assembly.GetManifestResourceStream("sprite");
using var sprite = SKImage.FromEncodedData(spritestream)
    ?? throw new InvalidOperationException("Original sprite decoding failed");
using var metadatastream = assembly.GetManifestResourceStream("metadata");
using var metadata = JsonDocument.Parse(metadatastream);
var frame = metadata.RootElement.GetProperty("frames")[0].GetProperty("frame");
var source = SKRect.Create(frame.GetProperty("x").GetSingle(), frame.GetProperty("y").GetSingle(),
    frame.GetProperty("w").GetSingle(), frame.GetProperty("h").GetSingle());
var scale = Math.Min(surface.Width / 384f, surface.Height / 700f);
canvas.Save();
canvas.Scale(scale);
using var fontstream = assembly.GetManifestResourceStream("font");
using var typeface = SKTypeface.FromStream(fontstream)
    ?? throw new InvalidOperationException("Original font decoding failed");
using var font = new SKFont(typeface, 34);
paint.Color = SKColors.White;
canvas.DrawText("Cut the Rope DX", 28, 110, SKTextAlign.Left, font, paint);
using var rope = new SKPath();
rope.MoveTo(192, 145);
rope.QuadTo(280, 220, 192, 310);
paint.Color = new SKColor(218, 190, 126);
paint.Style = SKPaintStyle.Stroke;
paint.StrokeWidth = 5;
canvas.DrawPath(rope, paint);
paint.Style = SKPaintStyle.Fill;
paint.Color = SKColors.White;
var sampling = new SKSamplingOptions(SKFilterMode.Linear, SKMipmapMode.None);
canvas.Save();
canvas.Translate(192, 330);
canvas.RotateDegrees(-18);
canvas.DrawImage(sprite, source, new SKRect(-70, -70, 70, 70), sampling, paint);
canvas.Restore();
canvas.Save();
canvas.ClipRect(new SKRect(70, 460, 300, 535));
paint.Color = new SKColor(255, 255, 255, 140);
canvas.DrawImage(sprite, source, new SKRect(85, 430, 215, 560), sampling, paint);
canvas.DrawImage(sprite, source, new SKRect(170, 440, 300, 570), sampling, paint);
canvas.Restore();
canvas.Restore();
surface.Flush();
if (probe.verifygraphics() != 1)
{
    throw new InvalidOperationException("Skia framebuffer readback failed");
}
Console.WriteLine("ctrdx-skia-probe: pass");

/*//////////////////////////////////////////////////////////////////////*/

public static partial class probe
{
    [JSExport]
    public static int add(int left, int right) => left + right;

    [LibraryImport("graphicshost", EntryPoint = "creategraphics")]
    internal static partial int creategraphics();

    [LibraryImport("graphicshost", EntryPoint = "graphicswidth")]
    internal static partial int graphicswidth();

    [LibraryImport("graphicshost", EntryPoint = "graphicsheight")]
    internal static partial int graphicsheight();

    [LibraryImport("graphicshost", EntryPoint = "verifygraphics")]
    internal static partial int verifygraphics();
}
