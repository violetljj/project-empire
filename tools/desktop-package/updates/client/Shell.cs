using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.Reflection;
using System.Windows.Forms;

namespace Empire.Update
{
    // Keep the scene and the main action in the same places as the skirmish
    // lobby. Buttons remain real, tab-accessible Windows controls.
    internal sealed partial class Shell : Form
    {
        public event Action Primary, Secondary, Browse, Rollback, Repair;
        const int W = 960, H = 540, LeftEdge = 586, Rail = 320;
        readonly float scale;
        readonly Bitmap painting, cavalry;
        readonly ToolTip tips = new ToolTip { InitialDelay = 320, AutoPopDelay = 16000 };
        readonly Choice main, alt, browse, rollback, repair, notes, info;
        ScreenState state;

        public Shell()
        {
            Text = "代号：帝国";
            FormBorderStyle = FormBorderStyle.None;
            MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            AutoScaleMode = AutoScaleMode.None;
            DoubleBuffered = true;
            BackColor = Night;
            Rectangle screen = Screen.PrimaryScreen.WorkingArea;
            using (Graphics desktop = Graphics.FromHwnd(IntPtr.Zero))
                scale = Math.Min(desktop.DpiX / 96f, Math.Min(screen.Width / (W + 20f), screen.Height / (H + 20f)));
            ClientSize = new Size(Px(W), Px(H));
            painting = PaintScene();
            cavalry = Asset("sortie.png");

            main = Add("主操作", 0, LeftEdge, 408, Rail, 57, () => Primary?.Invoke());
            alt = Add("其他操作", 1, LeftEdge, 471, 103, 40, () => Secondary?.Invoke());
            browse = Add("更改安装位置", 2, LeftEdge, 355, Rail, 41, () => Browse?.Invoke());
            repair = Add("修复游戏", 3, LeftEdge + 115, 471, 100, 40, () => Repair?.Invoke());
            rollback = Add("回退版本", 4, LeftEdge + 220, 471, 100, 40, () => Rollback?.Invoke());
            notes = Add("更新说明", 5, LeftEdge, 213, Rail, 114, () => ShowText("更新说明", state.Notes));
            info = Add("查看详情", 6, LeftEdge, 149, Rail, 61, () => ShowText(state.Status, state.Detail));
            Add("最小化", 7, W - 94, 0, 47, 42, () => WindowState = FormWindowState.Minimized);
            Add("关闭", 8, W - 47, 0, 47, 42, Close);
            AcceptButton = main;
            main.Enabled = false;
        }

        void ShowText(string title, string message)
        {
            MessageBox.Show(this, message, title, MessageBoxButtons.OK, MessageBoxIcon.None);
        }

        public void Present(ScreenState next)
        {
            if (IsDisposed || Disposing) return;
            state = next;
            main.Text = next.MainText ?? "";
            main.Enabled = next.MainEnabled;
            alt.Text = next.AltText ?? "";
            alt.Visible = alt.Text.Length != 0;
            repair.Visible = next.CanRepair;
            rollback.Visible = next.CanRollback;
            browse.Visible = next.CanBrowse && !HasProgress;
            notes.Visible = !string.IsNullOrWhiteSpace(next.Notes);
            notes.AccessibleDescription = next.Notes;
            tips.SetToolTip(browse, next.Folder ?? "");
            info.Visible = !string.IsNullOrWhiteSpace(next.Detail);
            info.TabStop = next.Error || next.Detail?.Length > 32;
            info.Cursor = info.TabStop ? Cursors.Hand : Cursors.Default;
            info.AccessibleDescription = next.Detail;
            AccessibleDescription = next.Status;
            if (info.TabStop) tips.SetToolTip(info, next.Detail);
            else tips.SetToolTip(info, "");
            // An optional secondary action takes the left slot. Otherwise the
            // maintenance actions balance each other under the main action.
            var buttons = new[] { alt, repair, rollback };
            int count = (alt.Text.Length > 0 ? 1 : 0) + (next.CanRepair ? 1 : 0) + (next.CanRollback ? 1 : 0);
            int width = Rail / Math.Max(1, count);
            int x = LeftEdge;
            foreach (var b in buttons)
            {
                if (b == alt ? alt.Text.Length == 0 : b == repair ? !next.CanRepair : !next.CanRollback) continue;
                b.Bounds = Box(x, 471, width, 40);
                x += width;
            }
            Invalidate(Box(LeftEdge - 2, 61, Rail + 4, 455), true);
        }

        bool HasProgress => state != null && state.Fraction >= 0;
        int Px(float px) => (int)Math.Round(px * scale);
        Rectangle Box(int x, int y, int width, int height) =>
            Rectangle.FromLTRB(Px(x), Px(y), Px(x + width), Px(y + height));

        static Bitmap Asset(string name)
        {
            using (var source = Assembly.GetExecutingAssembly().GetManifestResourceStream(name))
            using (var image = Image.FromStream(source))
                return new Bitmap(image);
        }

        Choice Add(string text, int index, int x, int y, int w, int h, Action onClick)
        {
            var b = new Choice(this)
            {
                Text = text, Name = text, TabIndex = index, Bounds = Box(x, y, w, h),
                Cursor = Cursors.Hand, Visible = index == 0 || index >= 7
            };
            if (index >= 7) tips.SetToolTip(b, text);
            b.Click += (_, __) => onClick();
            Controls.Add(b);
            return b;
        }

        protected override void WndProc(ref Message m)
        {
            base.WndProc(ref m);
            // Let Windows implement dragging/snap outside the button hit regions.
            const int HitTest = 0x84, Client = 1, Caption = 2;
            if (m.Msg == HitTest && m.Result == (IntPtr)Client &&
                GetChildAtPoint(PointToClient(new Point(m.LParam.ToInt32())), GetChildAtPointSkip.Invisible) == null)
                m.Result = (IntPtr)Caption;
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing)
            {
                tips.Dispose();
                painting?.Dispose();
                cavalry?.Dispose();
            }
            base.Dispose(disposing);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            e.Graphics.DrawImageUnscaled(painting, 0, 0);
            if (state != null) Foreground(Canvas(e.Graphics));
        }

        Graphics Canvas(Graphics g)
        {
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.InterpolationMode = InterpolationMode.HighQualityBicubic;
            g.TextRenderingHint = TextRenderingHint.AntiAliasGridFit;
            g.ScaleTransform(scale, scale);
            return g;
        }

        sealed class Choice : Button
        {
            readonly Shell owner;
            bool hover, pressed;

            public Choice(Shell shell)
            {
                owner = shell;
                DoubleBuffered = true;
                UseMnemonic = false;
                SetStyle(ControlStyles.UserPaint | ControlStyles.Opaque, true);
            }

            protected override void OnMouseEnter(EventArgs e) { base.OnMouseEnter(e); hover = true; Invalidate(); }
            protected override void OnMouseLeave(EventArgs e) { base.OnMouseLeave(e); hover = false; Invalidate(); }
            protected override void OnMouseDown(MouseEventArgs e) { base.OnMouseDown(e); pressed = true; Invalidate(); }
            protected override void OnMouseUp(MouseEventArgs e) { base.OnMouseUp(e); pressed = false; Invalidate(); }
            protected override void OnPaint(PaintEventArgs e)
            {
                Graphics g = e.Graphics;
                g.DrawImage(owner.painting, ClientRectangle, Bounds, GraphicsUnit.Pixel);
                owner.RenderChoice(owner.Canvas(g), this, Width / owner.scale, Height / owner.scale,
                    hover && Enabled, pressed && Enabled);
                if (Focused && ShowFocusCues)
                {
                    g.ResetTransform();
                    ControlPaint.DrawFocusRectangle(g, Rectangle.Inflate(ClientRectangle, -2, -2), Cream, Night);
                }
            }
        }
    }
}
