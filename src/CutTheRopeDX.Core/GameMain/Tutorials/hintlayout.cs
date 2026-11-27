using System;

using CutTheRopeDX.Framework.Visual;

namespace CutTheRopeDX.GameMain.Tutorials;

internal sealed class hintlayout(Text text, BaseElement bulb)
{
    private readonly float wrap = text.wrapWidth;

    /*//////////////////////////////////////////////////////////////////////*/

    internal void arrange(float left, float width)
    {
        const float margin = 24f;
        const float gap = 18f;
        float available = width - (2f * margin) - bulb.width - gap;
        if (available <= 0f)
        {
            return;
        }
        float fitted = MathF.Min(wrap, available);
        if (text.wrapWidth != fitted)
        {
            text.SetStringandWidth(text.GetString(), fitted);
        }
        BaseElement.CalculateTopLeft(text);
        BaseElement.CalculateTopLeft(bulb);
        float extent = bulb.width + gap + text.width;
        float origin = Math.Clamp(bulb.drawX, left + margin, left + width - margin - extent);
        bulb.translateX = origin - bulb.drawX;
        text.translateX = origin + bulb.width + gap - text.drawX;
        bulb.translateY = text.drawY + ((text.height - bulb.height) / 2f) - bulb.drawY;
    }
}
