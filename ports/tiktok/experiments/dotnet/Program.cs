using System;
using System.Runtime.InteropServices.JavaScript;
using System.Runtime.Versioning;

[assembly: SupportedOSPlatform("browser")]

Console.WriteLine($"ctrdx-dotnet-probe: {probe.add(20, 22)}");

/*//////////////////////////////////////////////////////////////////////*/

public static partial class probe
{
    [JSExport]
    public static int add(int left, int right)
    {
        return left + right;
    }
}
