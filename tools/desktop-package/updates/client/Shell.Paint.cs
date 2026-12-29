using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace Empire.Update
{
    internal sealed partial class Shell
    {
        static readonly Color Night = Color.FromArgb(12, 29, 44);
        static readonly Color Cream = Color.FromArgb(255, 244, 219);
        static readonly Color Gold = Color.FromArgb(255, 218, 152);
        static readonly Color Pale = Color.FromArgb(218, 226, 220);
        static readonly Color Muted = Color.FromArgb(177, 194, 199);
        static readonly Color Coral = Color.FromArgb(255, 171, 145);
        static readonly string Serif = InstalledFont("Noto Serif SC", "Source Han Serif SC", "STSong", "SimSun");
        static readonly string Sans = InstalledFont("Microsoft YaHei UI", "Microsoft YaHei", "Noto Sans SC");

        static string InstalledFont(params string[] options)
        {
            foreach (string option in options)
            {
                // Font silently substitutes a default. FontFamily distinguishes a
                // missing face from a localised one (e.g. SimSun / 宋体).
                try { using (var face = new FontFamily(option)) return face.Name; }
                catch (ArgumentException) { continue; }
            }
            return SystemFonts.MessageBoxFont.Name;
        }

        static void Caption(Graphics g, string text, float x, float y, float w, float h, float size,
            Color color, bool display = false, StringAlignment align = StringAlignment.Near, bool wrap = false)
        {
            if (string.IsNullOrEmpty(text)) return;
            using (var font = new Font(display ? Serif : Sans, size,
                display ? FontStyle.Bold : FontStyle.Regular, GraphicsUnit.Pixel))
            using (var ink = new SolidBrush(color))
            using (var fmt = new StringFormat(StringFormat.GenericTypographic))
            {
                fmt.Alignment = align;
                fmt.LineAlignment = wrap ? StringAlignment.Near : StringAlignment.Center;
                fmt.FormatFlags = wrap ? StringFormatFlags.LineLimit : StringFormatFlags.NoWrap;
                fmt.Trimming = StringTrimming.EllipsisCharacter;
                g.DrawString(text, font, ink, new RectangleF(x, y, w, h), fmt);
            }
        }

        // The flagship sits a little left of centre. Fade only its right bank
        // and the foot of the page, leaving the afternoon sun on the arches.
        Bitmap PaintScene()
        {
            var result = new Bitmap(ClientSize.Width, ClientSize.Height);
            using (var paper = Graphics.FromImage(result))
            using (var plate = Asset("hall.jpg"))
            {
                Graphics g = Canvas(paper);
                g.DrawImage(plate, -1, -1, W + 2, H + 2);
                Wash(g, 0, new[] { 0f, .43f, .53f, .62f, .79f, 1f }, 0, 0, 72, 202, 235, 244);
                Wash(g, 90, new[] { 0f, .14f, .51f, .7f, .93f, 1f }, 116, 0, 0, 77, 206, 236);
                using (var edge = new Pen(Color.FromArgb(80, Gold)))
                    g.DrawRectangle(edge, .5f, .5f, W - 1, H - 1);
                Crest(g, 55, 351);
                using (var font = new Font("Georgia", 14, FontStyle.Regular, GraphicsUnit.Pixel))
                using (var ink = new SolidBrush(Gold))
                {
                    float x = 98;
                    foreach (char c in "PROJECT EMPIRE")
                    {
                        string symbol = c.ToString();
                        g.DrawString(symbol, font, ink, x, 358, StringFormat.GenericTypographic);
                        x += (c == ' ' ? 5 : g.MeasureString(symbol, font, 80, StringFormat.GenericTypographic).Width) + 4;
                    }
                }
                Caption(g, "代号：帝国", 51, 387, 450, 82, 56, Cream, true);
            }
            return result;
        }

        static void Wash(Graphics g, int angle, float[] stops, params int[] alpha)
        {
            var area = new Rectangle(-1, -1, W + 2, H + 2);
            using (var veil = new LinearGradientBrush(area, Night, Night, angle))
            {
                veil.InterpolationColors = new ColorBlend(stops.Length) {
                    Colors = Array.ConvertAll(alpha, a => Color.FromArgb(a, Night)), Positions = stops
                };
                g.FillRectangle(veil, area);
            }
        }

        // The house mark from lobby.html, drawn at the display's native DPI.
        static void Crest(Graphics g, int x, int y)
        {
            var before = g.Save();
            g.TranslateTransform(x, y);
            g.ScaleTransform(.65f, .65f);
            using (var ink = new SolidBrush(Gold))
            using (var edge = new Pen(Gold, 1.6f))
            {
                g.FillPolygon(ink, new Point[] { new Point(24,1), new Point(28,8), new Point(24,12), new Point(20,8) });
                g.FillPolygon(ink, new Point[] { new Point(24,15), new Point(28,19), new Point(28,37),
                    new Point(24,41), new Point(20,37), new Point(20,19) });
                g.DrawLines(edge, new Point[] { new Point(4,24), new Point(4,32), new Point(24,46),
                    new Point(44,32), new Point(44,24) });
                for (int side = 0; side < 2; side++)
                {
                    g.FillPolygon(ink, new Point[] { new Point(4,11), new Point(16,19), new Point(16,34),
                        new Point(10,30), new Point(10,22), new Point(4,18) });
                    g.TranslateTransform(48, 0);
                    g.ScaleTransform(-1, 1);
                }
            }
            g.Restore(before);
        }

        static void Diamond(Graphics g, float x, float y, float radius, Color color)
        {
            using (var ink = new SolidBrush(color))
                g.FillPolygon(ink, new[] { new PointF(x - radius, y), new PointF(x, y - radius),
                    new PointF(x + radius, y), new PointF(x, y + radius) });
        }

        static void Rule(Graphics g, float x, float y, float width)
        {
            using (var ink = new LinearGradientBrush(new PointF(x, y), new PointF(x + width, y),
                Color.FromArgb(150, Gold), Color.FromArgb(16, Gold)))
                g.FillRectangle(ink, x, y, width, 1);
        }

        void Foreground(Graphics g)
        {
            string local = state.Installed, remote = state.Available;
            bool installed = !string.IsNullOrEmpty(local), offered = !string.IsNullOrEmpty(remote);
            string version = installed ? "当前版本  " + local : offered ? "游戏版本  " + remote : "游戏版本";
            if (installed && offered && local != remote) version = local + "   →   " + remote;
            Diamond(g, LeftEdge + 5, 81, 4.5f, Gold);
            Caption(g, version, LeftEdge + 19, 67, Rail - 19, 28, 14, Gold);
            Caption(g, state.Status, LeftEdge - 1, 99, Rail, 46,
                (state.Status?.Length ?? 0) > 10 ? 22 : 28, state.Error ? Coral : Cream, true);
            if (HasProgress)
            {
                float progress = (float)Math.Min(state.Fraction, 1);
                Caption(g, state.Amount, LeftEdge, 338, Rail - 108, 26, 14, Pale);
                Caption(g, state.Rate, LeftEdge + Rail - 112, 338, 112, 26, 14, Gold,
                    align: StringAlignment.Far);
                using (var track = new SolidBrush(Color.FromArgb(72, Muted)))
                using (var fill = new SolidBrush(Gold))
                {
                    g.FillRectangle(track, LeftEdge, 376, Rail, 3);
                    g.FillRectangle(fill, LeftEdge, 376, Rail * progress, 3);
                }
                Diamond(g, LeftEdge + (Rail - 8) * progress + 4, 377.5f, 4, Cream);
            }
        }

        void RenderChoice(Graphics g, Choice button, float w, float h, bool hover, bool pressed)
        {
            var highlight = hover ? Cream : Pale;
            if (button == main)
            {
                bool active = button.Enabled;
                Color light = active ? (hover ? Cream : Color.FromArgb(249, 222, 168)) : Color.FromArgb(55, Pale);
                Color dark = active ? (hover ? Gold : Color.FromArgb(219, 182, 123)) : Color.FromArgb(30, Pale);
                using (var brush = new LinearGradientBrush(new RectangleF(-1, -1, w + 2, h + 2), light, dark, 16f))
                    g.FillRectangle(brush, 0, 0, w, h);
                if (pressed) g.TranslateTransform(0, 1);
                int length = button.Text.Length;
                if (active && length <= 6)
                {
                    float width = Math.Min(w - 40 - length * 25, h * 205 / 72);
                    float height = width * 72 / 205;
                    g.DrawImage(cavalry, w - width + (hover ? 4 : 0), h - height, width, height);
                }
                string label = length > 6 ? button.Text : string.Join("\u2009", button.Text.ToCharArray());
                Caption(g, label, 22, 0, w - 30, h, 21, active ? Night : Pale, true);
            }
            else if (button == info)
            {
                Caption(g, state.Detail, 0, 1, w, h - 1, 14, highlight, wrap: true);
            }
            else if (button == notes)
            {
                Caption(g, button.Text, 0, 0, 94, 26, 16, hover ? Cream : Gold, true);
                Rule(g, 85, 13, w - 115);
                using (var pen = new Pen(hover ? Cream : Gold, 1.4f))
                    g.DrawLines(pen, new[] { new PointF(w - 12, 8), new PointF(w - 7, 13), new PointF(w - 12, 18) });
                Caption(g, state.Notes, 0, 35, w, h - 35, 14, highlight, wrap: true);
            }
            else if (button == browse)
            {
                using (var pen = new Pen(hover ? Cream : Gold, 1.4f))
                    g.DrawPolygon(pen, new Point[] { new Point(1,13), new Point(8,13), new Point(11,16),
                        new Point(19,16), new Point(19,27), new Point(1,27) });
                Caption(g, state.Folder, 30, 0, w - 108, h, 13, highlight);
                Caption(g, "更改位置", w - 75, 0, 74, h, 14, hover ? Cream : Gold, align: StringAlignment.Far);
            }
            else if (button == alt || button == repair || button == rollback)
            {
                Caption(g, button.Text, 0, 0, w, h, 14, hover ? Gold : Muted, align: StringAlignment.Center);
            }
            else
            {
                bool close = button.TabIndex == 8;
                if (hover)
                {
                    using (var fill = new SolidBrush(close ? Color.FromArgb(174, 60, 42) : Color.FromArgb(38, Cream)))
                        g.FillRectangle(fill, 0, 0, w, h);
                }
                float cx = w / 2, cy = h / 2;
                using (var pen = new Pen(highlight, 1.5f))
                {
                    if (!close) g.DrawLine(pen, cx - 6, cy, cx + 6, cy);
                    else
                    {
                        g.DrawLine(pen, cx - 6, cy - 6, cx + 6, cy + 6);
                        g.DrawLine(pen, cx - 6, cy + 6, cx + 6, cy - 6);
                    }
                }
            }
        }
    }
}
