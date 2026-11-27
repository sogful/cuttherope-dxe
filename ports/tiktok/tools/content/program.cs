using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Text.Json;
using System.Xml.Linq;

if (args.Length < 3 || args.Skip(3).Any(value => value is not ("--menu" or "--box" or "--skins"))
    || args.Skip(3).Distinct().Count() != args.Length - 3)
{
    throw new ArgumentException("Usage: content CONTENTROOT MAP OUTPUT [--menu] [--box] [--skins]");
}
bool menu = args.Contains("--menu");
bool box = args.Contains("--box");
bool skins = args.Contains("--skins");
string root = Path.GetFullPath(args[0]);
string maps = Path.Combine(root, "maps") + Path.DirectorySeparatorChar;
string map = Path.GetFullPath(Path.Combine(maps, args[1]));
if (!map.StartsWith(maps, StringComparison.OrdinalIgnoreCase)
    || !string.Equals(Path.GetExtension(map), ".xml", StringComparison.OrdinalIgnoreCase))
{
    throw new ArgumentException("Map must be an XML file within the content maps directory");
}
Environment.SetEnvironmentVariable("DX_CONTENT_ROOT", root);
Assembly assembly = Assembly.Load("CutTheRopeDX.Core");
Type scanner = assembly.GetType("CutTheRopeDX.GameMain.LevelResourceScanner", true);
Type controller = assembly.GetType("CutTheRopeDX.GameMain.CTRRootController", true);
Type packs = assembly.GetType("CutTheRopeDX.GameMain.PackConfig", true);
Type catalog = assembly.GetType("CutTheRopeDX.GameMain.Resources", true);
Type packnames = assembly.GetType("CutTheRopeDX.GameMain.MusicPackNames", true);
Type musicpacks = assembly.GetType("CutTheRopeDX.GameMain.MusicPacks", true);
Type fontconfig = assembly.GetType("CutTheRopeDX.GameMain.Resources+FontConfig", true);
Type languages = assembly.GetType("CutTheRopeDX.Framework.Language", true);
Type images = assembly.GetType("CutTheRopeDX.GameMain.Resources+Img", true);
string[] selectedmaps = box
    ? Enumerable.Range(1, (int)packs.GetMethod("GetLevelCount").Invoke(null, [0]))
        .Select(index => Path.Combine(maps, "1_" + index + ".xml")).ToArray()
    : [map];
List<string> animations = [];
Dictionary<string, string[]> groups = new(StringComparer.Ordinal)
{
    ["level"] = selectedmaps.SelectMany(filename => names(scanner.GetMethod("GetRequiredResources")
        .Invoke(null, [XElement.Load(filename)]))).Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal).ToArray(),
    ["startup"] = field(controller, "PackStartup"),
    ["commonimages"] = field(assembly.GetType("CutTheRopeDX.GameMain.StartupController", true), "PackCommonImages"),
    ["menulocalization"] = field(assembly.GetType("CutTheRopeDX.GameMain.StartupController", true), "PackLocalizationMenu"),
    ["menufonts"] = ["big_font"],
    ["sceneinit"] = new[] { "ObjBee", "ObjGhost" }
        .Select(name => (string)images.GetField(name).GetRawConstantValue()).ToArray(),
    ["gameplay"] = field(controller, "PackGame"),
    ["menu"] = field(controller, "PackMenu"),
    ["backgrounds"] = names(packs.GetMethod("GetBoxBackgrounds").Invoke(null, [0])),
    ["covers"] = names(packs.GetMethod("GetBoxCovers").Invoke(null, [0])),
    ["music"] = names(packs.GetMethod("GetMusicList").Invoke(null, [0]))
};
if (skins)
{
    using JsonDocument catalogdata = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(root, "images", "animations", "om_nom_skins.json")));
    List<string> resources = images.GetFields(BindingFlags.Public | BindingFlags.Static)
        .Where(member => member.IsLiteral && member.FieldType == typeof(string))
        .Select(member => (string)member.GetRawConstantValue())
        .Where(name => name.StartsWith("candies/", StringComparison.Ordinal) || name.StartsWith("traces_", StringComparison.Ordinal)).ToList();
    resources.Add((string)images.GetField("FingerTraceSkinOptions").GetRawConstantValue());
    foreach (JsonElement skin in catalogdata.RootElement.EnumerateArray())
    {
        if (skin.TryGetProperty("animationXml", out JsonElement animation))
        {
            string name = animation.GetString();
            if (Path.GetFileName(name) != name || !name.EndsWith(".xml", StringComparison.Ordinal))
            {
                throw new InvalidOperationException("Unexpected skin animation path");
            }
            animations.Add("images/animations/" + name);
        }
        if (skin.TryGetProperty("uniqueSounds", out JsonElement sounds))
        {
            Type soundcatalog = assembly.GetType("CutTheRopeDX.GameMain.Resources+Snd", true);
            foreach (JsonElement sound in sounds.EnumerateArray())
            {
                FieldInfo member = soundcatalog.GetField(sound.GetString())
                    ?? throw new InvalidOperationException("Unknown source skin sound: " + sound.GetString());
                resources.Add((string)member.GetRawConstantValue());
            }
        }
    }
    Type registry = assembly.GetType("CutTheRopeDX.GameMain.OmNomSkinRegistry", true);
    Type resolver = assembly.GetType("CutTheRopeDX.GameMain.OmNomSoundResolver", true);
    MethodInfo resolve = resolver.GetMethod("ResolveSoundResource");
    foreach (object skin in (System.Collections.IEnumerable)registry.GetProperty("XmlSkins").GetValue(null))
    {
        string[] sounds = (string[])skin.GetType().GetProperty("UniqueSounds").GetValue(skin);
        resources.AddRange(sounds.Select(sound => (string)resolve.Invoke(null, [skin, sound]))
            .Where(sound => !string.IsNullOrWhiteSpace(sound)));
    }
    animations.AddRange(new[] {"fx_sleep.xml", "fx_bubbles.xml"}.Select(name => "images/animations/" + name));
    foreach (string animation in animations.Distinct(StringComparer.Ordinal))
    {
        XElement document = XElement.Load(Path.Combine(root, animation));
        resources.AddRange(document.DescendantsAndSelf().Attributes("src").Select(attribute => attribute.Value));
    }
    groups["skins"] = resources.Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal).ToArray();
}
string[] selectedpacks = names(packs.GetMethod("GetMusicPack").Invoke(null, [0]));
foreach (string pack in selectedpacks)
{
    FieldInfo member = packnames.GetFields(BindingFlags.Static | BindingFlags.Public)
        .Single(candidate => candidate.IsLiteral && (string)candidate.GetRawConstantValue() == pack);
    groups["music"] = groups["music"].Concat(field(musicpacks, member.Name))
        .Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal).ToArray();
}
if (menu)
{
    groups["music"] = groups["music"].Concat(["menu_music", "menu_music_xmas"])
        .Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal).ToArray();
}
string[] selected = groups.Where(pair => menu || pair.Key is not ("menu" or "menufonts" or "menulocalization"))
    .SelectMany(pair => pair.Value)
    .Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal).ToArray();
string[] bootstrap = groups.Where(pair => pair.Key is not ("level" or "skins")
        && (menu || pair.Key is not ("menu" or "menufonts" or "menulocalization")))
    .SelectMany(pair => pair.Value)
    .Concat(names(scanner.GetMethod("GetRequiredResources").Invoke(null, [XElement.Load(map)])))
    .Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal).ToArray();
Dictionary<string, string[]> categories = new(StringComparer.Ordinal);
foreach (string category in new[] {"backgrounds", "images", "sounds", "music", "fonts"})
{
    categories[category] = selected.Where(name => classify(name) == category).ToArray();
}
string[] unknown = selected.Where(name => classify(name) == "unknown").ToArray();
if (unknown.Length != 0)
{
    throw new InvalidOperationException("Unclassified source resources: " + string.Join(", ", unknown));
}
SortedSet<string> paths = new(selectedmaps.Select(filename => Path.GetRelativePath(root, filename).Replace('\\', '/'))
    .Concat(animations), StringComparer.Ordinal);
foreach (string name in categories["images"])
{
    paths.Add("images/" + name + ".png");
    paths.Add("images/" + name + ".json");
}
foreach (string name in categories["backgrounds"])
{
    paths.Add("images/backgrounds/" + name + ".png");
}
foreach (string name in categories["sounds"])
{
    paths.Add("sounds/sfx/" + name + ".wav");
}
foreach (string name in categories["music"])
{
    paths.Add("sounds/" + name + ".flac");
}
foreach (string name in categories["fonts"])
{
    object configuration = fontconfig.GetMethod("GetConfiguration").Invoke(null,
        [name, Convert.ToInt32(Enum.Parse(languages, "LANGEN"))]);
    paths.Add("fonts/" + configuration.GetType().GetProperty("FontFile").GetValue(configuration));
}
foreach (string name in new[] { "packlist.json", "ctroriginal_packs.json", "locales/en.json",
    "images/animations/om_nom_skins.json" })
{
    paths.Add(name);
}
var assets = paths.Select(name =>
{
    string filename = Path.GetFullPath(Path.Combine(root, name));
    if (!filename.StartsWith(root + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase))
    {
        throw new InvalidOperationException("Asset escapes content root: " + name);
    }
    byte[] bytes = File.ReadAllBytes(filename);
    return new { path = name, bytes = bytes.Length, sha256 = hash(bytes) };
}).ToArray();
string output = Path.GetFullPath(args[2]);
Directory.CreateDirectory(Path.GetDirectoryName(output));
byte[] json = JsonSerializer.SerializeToUtf8Bytes(new
{
    schema = 1,
    created = DateTimeOffset.UtcNow,
    scope = "source scanner and controller resource packs for original box zero; not complete startup content coverage",
    map = new {path = Path.GetRelativePath(root, map).Replace('\\', '/'), sha256 = hash(File.ReadAllBytes(map))},
    core = new {assembly = assembly.GetName().Name, sha256 = hash(File.ReadAllBytes(assembly.Location))},
    groups,
    musicpacks = selectedpacks,
    categories,
    selected,
    bootstrap,
    language = "en",
    assets,
    bytes = assets.Sum(asset => (long)asset.bytes),
    pending = new[] {"runtime content misses", "phone execution"}
}, new JsonSerializerOptions {WriteIndented = true});
using (FileStream stream = new(output, FileMode.Create, FileAccess.Write, FileShare.Read))
{
    stream.Write(json);
    stream.Flush(true);
}
Console.WriteLine(JsonSerializer.Serialize(new {output, resources = selected.Length}));

/*//////////////////////////////////////////////////////////////////////*/

static string[] names(object value)
{
    return ((IEnumerable<string>)value).Where(name => !string.IsNullOrWhiteSpace(name))
        .Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal).ToArray();
}

static string[] field(Type type, string name)
{
    FieldInfo member = type.GetField(name, BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic)
        ?? throw new MissingFieldException(type.FullName, name);
    return names(member.GetValue(null));
}

string classify(string name)
{
    foreach ((string method, string category) in new[]
    {
        ("IsBackgroundImg", "backgrounds"), ("IsImage", "images"),
        ("IsSound", "sounds"), ("IsMusic", "music"), ("IsFont", "fonts")
    })
    {
        if ((bool)catalog.GetMethod(method).Invoke(null, [name]))
        {
            return category;
        }
    }
    return "unknown";
}

static string hash(byte[] bytes)
{
    return Convert.ToHexStringLower(SHA256.HashData(bytes));
}
