using System;
using System.IO;
internal static class Fixture
{
    static void Main()
    {
        var path = Environment.GetEnvironmentVariable("EMPIRE_LAUNCH_TEST");
        if (!string.IsNullOrEmpty(path))
            File.WriteAllText(path, File.ReadAllText("update.txt"));
    }
}
