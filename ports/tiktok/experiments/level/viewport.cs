using System;

internal readonly record struct viewport(int width, int height, int top)
{
    public static viewport fit(int width, int height)
    {
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(width);
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(height);
        int bounded = Math.Min(height, (int)Math.Round(width * 16.0 / 9.0));
        return new viewport(width, bounded, (height - bounded) / 2);
    }

    public bool contains(double x, double y)
    {
        return x >= 0 && x < width && y >= top && y < top + height;
    }
}
