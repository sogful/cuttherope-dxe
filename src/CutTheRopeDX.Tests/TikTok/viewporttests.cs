using CutTheRopeDX.Framework;
using CutTheRopeDX.Framework.Platform;
using CutTheRopeDX.GameMain;

using Xunit;

namespace CutTheRopeDX.Tests.TikTok;

public sealed class viewporttests
{
    [Theory]
    [InlineData(1080, 2391, 1920, 235)]
    [InlineData(1080, 1920, 1920, 0)]
    [InlineData(750, 1334, 1333, 0)]
    [InlineData(1920, 1080, 1080, 0)]
    public void capsheightwithoutstretching(int width, int height, int expectedheight, int expectedtop)
    {
        var layout = viewport.fit(width, height);
        Assert.Equal(width, layout.width);
        Assert.Equal(expectedheight, layout.height);
        Assert.Equal(expectedtop, layout.top);
    }

    [Fact]
    public void barpressesstayoutsidethegame()
    {
        var layout = viewport.fit(1080, 2391);
        Assert.False(layout.contains(540, 234));
        Assert.True(layout.contains(540, 235));
        Assert.True(layout.contains(540, 2154));
        Assert.False(layout.contains(540, 2155));
        Assert.False(layout.contains(-1, 1000));
        Assert.False(layout.contains(1080, 1000));
    }

    /*//////////////////////////////////////////////////////////////////////*/

    [Fact]
    public void mobilewindowkeepscandyscaleacrosswiderlevels()
    {
        var bounds = new CTRRectangle(0, 0, 1440, 2560);
        var first = GameplayCamera.window(960, 1440, 960);
        var second = GameplayCamera.window(1920, 1440, 960);
        var firstfit = LayoutMath.FitCamera(first, bounds, 0.5f, 0.5f);
        var secondfit = LayoutMath.FitCamera(second, bounds, 0.5f, 0.5f);
        Assert.Equal(firstfit.Scale, secondfit.Scale);
        Assert.Equal(960f, secondfit.VisibleWorld.w);
        Assert.True(GameplayCamera.HasTravel(1920f - second.w, secondfit.VisibleWorld.w - second.w));
    }

    [Fact]
    public void defaultwindowretainsotherhostframing()
    {
        var layout = GameplayCamera.window(1920, 1440);
        Assert.Equal(1920f, layout.w);
        Assert.Equal(1440f, layout.h);
    }

    [Theory]
    [InlineData(320f, 320f)]
    [InlineData(1184f, 704f)]
    [InlineData(1769f, 1280f)]
    [InlineData(2240f, 1280f)]
    public void mobiletrackingfollowsthecandyacrossthelevel(float candy, float expected)
    {
        var bounds = new CTRRectangle(320f, 0f, 1920f, 1440f);
        var window = GameplayCamera.window(bounds.w, bounds.h, 960f);
        var range = GameplayCamera.range(bounds, window);
        var tracked = GameplayCamera.track(candy, 609f, bounds, window);
        Assert.Equal(960f, range.w);
        Assert.Equal(expected, tracked.X);
        Assert.Equal(0f, tracked.Y);
        var anchor = GameplayCamera.Anchor(tracked.X, range.x, range.w, 0f);
        var view = new CTRRectangle(range.x + (range.w * anchor), range.y, window.w, window.h);
        Assert.InRange(candy, view.x, view.x + view.w);
    }

    [Fact]
    public void defaulttrackingretainsdesignboxrange()
    {
        var bounds = new CTRRectangle(-520f, 0f, 3600f, 2000f);
        var window = GameplayCamera.window(bounds.w, bounds.h);
        var range = GameplayCamera.range(bounds, window);
        var tracked = GameplayCamera.track(1000f, 1000f, bounds, window);
        Assert.Equal(1040f, range.w);
        Assert.Equal(560f, range.h);
        Assert.Equal(-280f, tracked.X);
        Assert.Equal(280f, tracked.Y);
    }
}
