using System;
using System.IO;
using System.Linq;
using System.Xml.Linq;

using CutTheRopeDX.Framework.Visual;
using CutTheRopeDX.GameMain.Tutorials;
using CutTheRopeDX.Tests.Interactions;

using Xunit;

namespace CutTheRopeDX.Tests.Tutorials
{
    public sealed class layouttests
    {
        [Theory]
        [InlineData(1, 704f, 960f)]
        [InlineData(1, 1280f, 960f)]
        [InlineData(1, 704f, 480f)]
        [InlineData(13, 800f, 960f)]
        public void hintrowfitsduringcameratravel(int level, float left, float width)
        {
            _ = HeadlessGame.Boot();
            var scene = HeadlessGame.LoadLevel(0, level);
            var prompts = scene.TutorialPrompts();
            var text = Assert.IsType<TutorialText>(Assert.Single(prompts, prompt => prompt.IsText).Visual);
            var bulb = Assert.Single(prompts, prompt => !prompt.IsText).Visual;
            var original = (text.x, text.y, bulb.x, bulb.y);
            var layout = Assert.IsType<TutorialVisualFactory>(typeof(CutTheRopeDX.GameMain.GameScene)
                .GetField("hintvisuals", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic)
                .GetValue(scene));
            foreach (float origin in new[] {left, left + 100f, left})
            {
                layout.arrange(origin, width);
                BaseElement.CalculateTopLeft(text);
                BaseElement.CalculateTopLeft(bulb);
                float bulbleft = bulb.drawX + bulb.translateX;
                float textleft = text.drawX + text.translateX;
                Assert.InRange(bulbleft, origin + 24f, origin + width - 24f);
                Assert.True(textleft >= bulbleft + bulb.width + 18f);
                Assert.True(textleft + text.width <= origin + width - 24f);
                Assert.Equal(text.drawY + (text.height / 2f),
                    bulb.drawY + bulb.translateY + (bulb.height / 2f));
                Assert.Equal(original, (text.x, text.y, bulb.x, bulb.y));
            }
        }

        /*//////////////////////////////////////////////////////////////////////*/

        [Fact]
        public void firstlevelpromptsfitwithintheauthoredmap()
        {
            XElement map = XElement.Load(Path.Combine(AppContext.BaseDirectory, "content", "maps", "1_1.xml"));
            float right = float.Parse(map.Descendants("map").First().Attribute("width").Value,
                System.Globalization.CultureInfo.InvariantCulture) * 3f;
            foreach (XElement prompt in map.Descendants("tutorialText").Where(node => node.Attribute("locale")?.Value == "en"))
            {
                float x = float.Parse(prompt.Attribute("x").Value, System.Globalization.CultureInfo.InvariantCulture) * 3f;
                float width = float.Parse(prompt.Attribute("width").Value, System.Globalization.CultureInfo.InvariantCulture) * 3f;
                float fitted = TutorialText.fitwidth(width, x, right);
                Assert.True(fitted > 0f);
                Assert.True(x + fitted <= right);
                Assert.True(fitted <= width);
            }
        }

        /*//////////////////////////////////////////////////////////////////////*/

        [Theory]
        [InlineData(200f, 100f, 500f, 200f)]
        [InlineData(-1f, 100f, 500f, -1f)]
        [InlineData(200f, 600f, 500f, 200f)]
        public void preservesfittingautomaticandoffmaptext(float width, float x, float right, float expected)
        {
            Assert.Equal(expected, TutorialText.fitwidth(width, x, right));
        }
    }
}
