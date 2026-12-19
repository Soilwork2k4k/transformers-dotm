using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading.Tasks;
using System.Windows.Forms;

[assembly: System.Reflection.AssemblyTitle("Transformers: Dark of the Moon Setup")]
[assembly: System.Reflection.AssemblyProduct("Transformers: Dark of the Moon")]
[assembly: System.Reflection.AssemblyVersion("1.1.6.0")]
[assembly: System.Reflection.AssemblyFileVersion("1.1.6.0")]

namespace DotmSetup
{
    internal static class Program
    {
        [DllImport("user32.dll")]
        private static extern bool SetProcessDPIAware();

        [STAThread]
        private static int Main(string[] args)
        {
            try
            {
                SetProcessDPIAware();
            }
            catch
            {
            }

            if (args.Length >= 1 && IsAuto(args[0]))
            {
                if (args.Length < 3)
                {
                    return 2;
                }
                string mode = args.Length >= 4 ? NormalizeMode(args[3]) : "ru";
                if (mode == null)
                {
                    return 2;
                }
                return Setup.Run(args[1], args[2], mode, null);
            }

            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.ThreadException += delegate(object sender,
                System.Threading.ThreadExceptionEventArgs e)
            {
                Crash(e.Exception);
            };
            AppDomain.CurrentDomain.UnhandledException += delegate(object sender,
                UnhandledExceptionEventArgs e)
            {
                Crash(e.ExceptionObject as Exception);
            };
            string uiLanguage = FindLanguage(args);
            bool english;
            if (uiLanguage != null)
            {
                english = uiLanguage == "en";
            }
            else
            {
                using (var picker = new LanguageForm())
                {
                    if (picker.ShowDialog() != DialogResult.OK)
                    {
                        return 0;
                    }
                    english = picker.English;
                }
            }
            try
            {
                Application.Run(new SetupForm(english));
            }
            catch (Exception ex)
            {
                Crash(ex);
                return 1;
            }
            return 0;
        }

        private static bool IsAuto(string value)
        {
            return string.Equals(value, "auto", StringComparison.OrdinalIgnoreCase)
                || string.Equals(value, "--auto", StringComparison.OrdinalIgnoreCase)
                || string.Equals(value, "/auto", StringComparison.OrdinalIgnoreCase);
        }

        private static string NormalizeMode(string value)
        {
            if (string.Equals(value, "ru", StringComparison.OrdinalIgnoreCase)
                || string.Equals(value, "russian", StringComparison.OrdinalIgnoreCase)
                || string.Equals(value, "rus", StringComparison.OrdinalIgnoreCase))
            {
                return "ru";
            }
            if (string.Equals(value, "original", StringComparison.OrdinalIgnoreCase)
                || string.Equals(value, "stock", StringComparison.OrdinalIgnoreCase)
                || string.Equals(value, "orig", StringComparison.OrdinalIgnoreCase)
                || string.Equals(value, "en", StringComparison.OrdinalIgnoreCase)
                || string.Equals(value, "english", StringComparison.OrdinalIgnoreCase))
            {
                return "original";
            }
            return null;
        }

        private static string FindLanguage(string[] args)
        {
            for (int i = 0; i < args.Length; i++)
            {
                string arg = args[i];
                string value = null;
                if ((string.Equals(arg, "--lang", StringComparison.OrdinalIgnoreCase)
                    || string.Equals(arg, "/lang", StringComparison.OrdinalIgnoreCase))
                    && i + 1 < args.Length)
                {
                    value = args[i + 1];
                }
                else if (arg.StartsWith("--lang=", StringComparison.OrdinalIgnoreCase))
                {
                    value = arg.Substring(7);
                }
                if (value != null)
                {
                    if (value.StartsWith("ru", StringComparison.OrdinalIgnoreCase))
                    {
                        return "ru";
                    }
                    if (value.StartsWith("en", StringComparison.OrdinalIgnoreCase))
                    {
                        return "en";
                    }
                }
            }
            return null;
        }

        private static void Crash(Exception ex)
        {
            try
            {
                File.AppendAllText(Path.Combine(Path.GetTempPath(),
                    "DotmSetup.crash.log"), (ex == null ? "unknown" : ex.ToString())
                    + Environment.NewLine, new UTF8Encoding(false));
            }
            catch
            {
            }
            MessageBox.Show(ex == null ? "Unexpected error." : ex.Message,
                "Transformers: Dark of the Moon", MessageBoxButtons.OK,
                MessageBoxIcon.Error);
        }
    }

    internal static class Theme
    {
        public static readonly Color Bg = Color.FromArgb(4, 12, 22);
        public static readonly Color Panel = Color.FromArgb(6, 20, 33);
        public static readonly Color PanelHot = Color.FromArgb(9, 30, 48);
        public static readonly Color Border = Color.FromArgb(31, 68, 94);
        public static readonly Color BorderHot = Color.FromArgb(62, 135, 177);
        public static readonly Color Text = Color.FromArgb(234, 244, 255);
        public static readonly Color Muted = Color.FromArgb(151, 174, 196);
        public static readonly Color Dim = Color.FromArgb(92, 119, 144);
        public static readonly Color Red = Color.FromArgb(205, 24, 51);
        public static readonly Color RedHot = Color.FromArgb(247, 51, 76);
        public static readonly Color Blue = Color.FromArgb(34, 139, 238);
        public static readonly Color BlueHot = Color.FromArgb(91, 186, 255);
        public static readonly Color Cyan = Color.FromArgb(118, 222, 255);
        public static readonly Color Green = Color.FromArgb(74, 212, 158);

        public static readonly Font Logo = MakeFont(42F, FontStyle.Bold, true);
        public static readonly Font LogoSmall = MakeFont(35F, FontStyle.Bold, true);
        public static readonly Font LogoSub = MakeFont(10F, FontStyle.Bold, true);
        public static readonly Font LogoSubSmall = MakeFont(9F, FontStyle.Bold, true);
        public static readonly Font TitleSmall = MakeFont(16F, FontStyle.Bold, true);
        public static readonly Font Heading = MakeFont(11.5F, FontStyle.Bold, true);
        public static readonly Font HeadingSmall = MakeFont(9F, FontStyle.Bold, true);
        public static readonly Font Hud = MakeFont(8F, FontStyle.Bold, true);
        public static readonly Font Body = MakeFont(9.5F, FontStyle.Regular, false);
        public static readonly Font BodySmall = MakeFont(8.2F, FontStyle.Regular, false);
        public static readonly Font Button = MakeFont(10F, FontStyle.Bold, true);
        public static readonly Font Mono = MakeMono(8.5F);

        private static Font MakeFont(float size, FontStyle style, bool heading)
        {
            string[] names = heading
                ? new[] { "Bahnschrift", "Segoe UI Semibold", "Segoe UI" }
                : new[] { "Segoe UI", "Tahoma" };
            foreach (string name in names)
            {
                try
                {
                    return new Font(name, size, style, GraphicsUnit.Point);
                }
                catch
                {
                }
            }
            return new Font(FontFamily.GenericSansSerif, size, style, GraphicsUnit.Point);
        }

        private static Font MakeMono(float size)
        {
            try
            {
                return new Font("Consolas", size);
            }
            catch
            {
                return new Font(FontFamily.GenericMonospace, size);
            }
        }
    }

    internal static class Draw
    {
        public static void Text(Graphics g, string text, Font font, Color color,
            Rectangle bounds, TextFormatFlags flags)
        {
            TextRenderer.DrawText(g, text, font, bounds, color, flags);
        }

        public static void Text(Graphics g, string text, Font font, Color color,
            Point point)
        {
            TextRenderer.DrawText(g, text, font, point, color,
                TextFormatFlags.NoPadding | TextFormatFlags.NoPrefix);
        }
    }

    internal static class Hud
    {
        public static GraphicsPath Angular(RectangleF rect, float cut)
        {
            float c = Math.Min(cut, Math.Min(rect.Width, rect.Height) / 3F);
            var path = new GraphicsPath();
            path.AddPolygon(new[]
            {
                new PointF(rect.Left + c, rect.Top),
                new PointF(rect.Right - c, rect.Top),
                new PointF(rect.Right, rect.Top + c),
                new PointF(rect.Right, rect.Bottom - c),
                new PointF(rect.Right - c, rect.Bottom),
                new PointF(rect.Left + c, rect.Bottom),
                new PointF(rect.Left, rect.Bottom - c),
                new PointF(rect.Left, rect.Top + c),
            });
            path.CloseFigure();
            return path;
        }

        public static void FillAngular(Graphics g, RectangleF rect, float cut,
            Brush brush)
        {
            using (GraphicsPath path = Angular(rect, cut))
            {
                g.FillPath(brush, path);
            }
        }

        public static void DrawAngular(Graphics g, RectangleF rect, float cut,
            Pen pen)
        {
            using (GraphicsPath path = Angular(rect, cut))
            {
                g.DrawPath(pen, path);
            }
        }

        public static void Center(Graphics g, string text, Font font, Color color,
            int centerX, int y, int width)
        {
            TextRenderer.DrawText(g, text, font,
                new Rectangle(centerX - width / 2, y, width, 40), color,
                TextFormatFlags.HorizontalCenter | TextFormatFlags.NoPrefix
                | TextFormatFlags.NoPadding);
        }

        public static void Logo(Graphics g, int centerX, int top, bool compact)
        {
            Font titleFont = compact ? Theme.LogoSmall : Theme.Logo;
            Font subFont = compact ? Theme.LogoSubSmall : Theme.LogoSub;
            float spacing = compact ? 1.7F : 2.6F;
            g.TextRenderingHint = TextRenderingHint.AntiAliasGridFit;

            using (var format = (StringFormat)StringFormat.GenericTypographic.Clone())
            {
                format.FormatFlags |= StringFormatFlags.NoWrap
                    | StringFormatFlags.NoClip;
                format.Trimming = StringTrimming.None;

                string title = "TRANSFORMERS";
                string subtitle = "DARK OF THE MOON";
                float width = Measure(g, title, titleFont, spacing, format);
                float x = centerX - width / 2F;
                float titleHeight = titleFont.GetHeight(g);

                using (var shadow = new SolidBrush(Color.FromArgb(210, 0, 3, 8)))
                {
                    DrawSpaced(g, title, titleFont, spacing, x + 3F, top + 5F,
                        shadow, format);
                }

                var titleRect = new RectangleF(x, top, Math.Max(2F, width),
                    Math.Max(2F, titleHeight * 1.1F));
                using (var brush = new LinearGradientBrush(titleRect,
                    Color.FromArgb(250, 254, 255), Color.FromArgb(91, 121, 146),
                    90F))
                {
                    brush.InterpolationColors = Blend(new[]
                    {
                        Color.FromArgb(249, 253, 255),
                        Color.FromArgb(196, 218, 234),
                        Color.FromArgb(92, 124, 149),
                        Color.FromArgb(218, 237, 250),
                    }, new[] { 0F, 0.38F, 0.62F, 1F });
                    DrawSpaced(g, title, titleFont, spacing, x, top, brush, format);
                }

                float subTop = top + titleHeight - 5F;
                float subWidth = Measure(g, subtitle, subFont, 5.5F, format);
                float subX = centerX - subWidth / 2F;
                using (var shadow = new SolidBrush(Color.FromArgb(210, 0, 3, 8)))
                {
                    DrawSpaced(g, subtitle, subFont, 5.5F, subX + 2F, subTop + 3F,
                        shadow, format);
                }
                using (var brush = new SolidBrush(Color.FromArgb(198, 226, 246)))
                {
                    DrawSpaced(g, subtitle, subFont, 5.5F, subX, subTop, brush,
                        format);
                }

                float lineY = subTop + subFont.GetHeight(g) + 4F;
                using (var brush = new LinearGradientBrush(
                    new RectangleF(centerX - 190F, lineY, 380F, 1.5F),
                    Color.FromArgb(0, 118, 222, 255), Theme.Cyan, 0F))
                {
                    brush.InterpolationColors = Blend(new[]
                    {
                        Color.FromArgb(0, 118, 222, 255),
                        Color.FromArgb(190, 118, 222, 255),
                        Color.FromArgb(0, 118, 222, 255),
                    }, new[] { 0F, 0.5F, 1F });
                    g.FillRectangle(brush, centerX - 190F, lineY, 380F, 1.5F);
                }
            }
        }

        public static void Section(Graphics g, string index, string text,
            int x, int y)
        {
            using (var brush = new SolidBrush(Theme.Red))
            {
                g.FillRectangle(brush, x, y + 2, 3, 13);
            }
            Draw.Text(g, index, Theme.Mono, Theme.Dim,
                new Rectangle(x + 10, y, 34, 18),
                TextFormatFlags.NoPrefix | TextFormatFlags.NoPadding);
            Draw.Text(g, text, Theme.Hud, Theme.Muted,
                new Rectangle(x + 42, y, 480, 18),
                TextFormatFlags.NoPrefix | TextFormatFlags.NoPadding);
        }

        public static void Corners(Graphics g, Rectangle rect, Color color)
        {
            using (var pen = new Pen(Color.FromArgb(150, color), 1F))
            {
                int len = 22;
                g.DrawLine(pen, rect.Left, rect.Top, rect.Left + len, rect.Top);
                g.DrawLine(pen, rect.Left, rect.Top, rect.Left, rect.Top + len);
                g.DrawLine(pen, rect.Right - len, rect.Top, rect.Right, rect.Top);
                g.DrawLine(pen, rect.Right, rect.Top, rect.Right, rect.Top + len);
                g.DrawLine(pen, rect.Left, rect.Bottom - len, rect.Left, rect.Bottom);
                g.DrawLine(pen, rect.Left, rect.Bottom, rect.Left + len, rect.Bottom);
                g.DrawLine(pen, rect.Right, rect.Bottom - len, rect.Right, rect.Bottom);
                g.DrawLine(pen, rect.Right - len, rect.Bottom, rect.Right, rect.Bottom);
            }
        }

        public static ColorBlend Blend(Color[] colors, float[] positions)
        {
            var blend = new ColorBlend(colors.Length);
            blend.Colors = colors;
            blend.Positions = positions;
            return blend;
        }

        private static float Measure(Graphics g, string text, Font font,
            float spacing, StringFormat format)
        {
            float width = 0F;
            foreach (char c in text)
            {
                width += g.MeasureString(c.ToString(), font, PointF.Empty,
                    format).Width + spacing;
            }
            return Math.Max(0F, width - spacing);
        }

        private static void DrawSpaced(Graphics g, string text, Font font,
            float spacing, float x, float y, Brush brush, StringFormat format)
        {
            float cursor = x;
            foreach (char c in text)
            {
                string glyph = c.ToString();
                if (c != ' ')
                {
                    g.DrawString(glyph, font, brush, cursor, y, format);
                }
                cursor += g.MeasureString(glyph, font, PointF.Empty, format).Width
                    + spacing;
            }
        }
    }

    internal static class Native
    {
        public const int WM_NCLBUTTONDOWN = 0xA1;
        public const int HT_CAPTION = 0x2;
        public const int EM_SETCUEBANNER = 0x1501;

        [DllImport("user32.dll")]
        public static extern bool ReleaseCapture();

        [DllImport("user32.dll")]
        public static extern IntPtr SendMessage(IntPtr hWnd, int msg, IntPtr wParam,
            IntPtr lParam);

        [DllImport("user32.dll", CharSet = CharSet.Unicode)]
        public static extern IntPtr SendMessage(IntPtr hWnd, int msg, IntPtr wParam,
            string lParam);
    }

    internal class ThemedForm : Form
    {
        private static Image backdrop;

        public ThemedForm()
        {
            SetStyle(ControlStyles.AllPaintingInWmPaint
                | ControlStyles.UserPaint
                | ControlStyles.OptimizedDoubleBuffer
                | ControlStyles.ResizeRedraw, true);
            FormBorderStyle = FormBorderStyle.None;
            BackColor = Theme.Bg;
            Font = Theme.Body;
            AutoScaleMode = AutoScaleMode.Dpi;
            AutoScaleDimensions = new SizeF(96F, 96F);
            StartPosition = FormStartPosition.CenterScreen;
            DoubleBuffered = true;
            BackgroundImage = Backdrop;
            BackgroundImageLayout = ImageLayout.Stretch;
            KeyPreview = true;
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing)
            {
                BackgroundImage = null;
            }
            base.Dispose(disposing);
        }

        public static Image Backdrop
        {
            get
            {
                if (backdrop == null)
                {
                    backdrop = BuildBackdrop();
                }
                return backdrop;
            }
        }

        private static Image BuildBackdrop()
        {
            const int width = 1792;
            const int height = 1024;
            var bitmap = new Bitmap(width, height);
            using (Graphics g = Graphics.FromImage(bitmap))
            {
                g.SmoothingMode = SmoothingMode.HighQuality;
                g.InterpolationMode = InterpolationMode.HighQualityBicubic;
                g.PixelOffsetMode = PixelOffsetMode.HighQuality;

                Image source = null;
                try
                {
                    using (Stream stream = Assembly.GetExecutingAssembly()
                        .GetManifestResourceStream("InstallBg"))
                    {
                        if (stream != null)
                        {
                            source = Image.FromStream(stream);
                        }
                    }
                }
                catch
                {
                }

                if (source != null)
                {
                    float scale = Math.Max((float)width / source.Width,
                        (float)height / source.Height);
                    int drawWidth = (int)(source.Width * scale);
                    int drawHeight = (int)(source.Height * scale);
                    g.DrawImage(source, (width - drawWidth) / 2,
                        (height - drawHeight) / 2, drawWidth, drawHeight);
                    source.Dispose();
                }
                else
                {
                    using (var brush = new LinearGradientBrush(
                        new Rectangle(0, 0, width, height),
                        Color.FromArgb(14, 42, 66), Color.FromArgb(3, 8, 15), 35F))
                    {
                        g.FillRectangle(brush, 0, 0, width, height);
                    }
                }

                using (var tint = new SolidBrush(Color.FromArgb(24, 0, 26, 48)))
                {
                    g.FillRectangle(tint, 0, 0, width, height);
                }
                using (var left = new LinearGradientBrush(
                    new Rectangle(0, 0, width, height),
                    Color.FromArgb(244, 2, 7, 14),
                    Color.FromArgb(28, 2, 7, 14), LinearGradientMode.Horizontal))
                {
                    g.FillRectangle(left, 0, 0, width, height);
                }
                using (var top = new LinearGradientBrush(
                    new Rectangle(0, 0, width, height / 3),
                    Color.FromArgb(205, 2, 8, 16),
                    Color.FromArgb(0, 2, 8, 16), LinearGradientMode.Vertical))
                {
                    g.FillRectangle(top, 0, 0, width, height / 3);
                }
                using (var bottom = new LinearGradientBrush(
                    new Rectangle(0, height * 2 / 3, width, height / 3),
                    Color.FromArgb(0, 2, 7, 13),
                    Color.FromArgb(190, 2, 7, 13), LinearGradientMode.Vertical))
                {
                    g.FillRectangle(bottom, 0, height * 2 / 3, width, height / 3);
                }
            }
            return bitmap;
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            using (var pen = new Pen(Color.FromArgb(130, 36, 82, 112)))
            {
                e.Graphics.DrawRectangle(pen, 0, 0, ClientSize.Width - 1,
                    ClientSize.Height - 1);
            }
            using (var pen = new Pen(Color.FromArgb(80, Theme.Cyan), 1F))
            {
                e.Graphics.DrawLine(pen, 0, 1, ClientSize.Width - 1, 1);
            }
        }
    }

    internal class DragArea : Control
    {
        public DragArea()
        {
            SetStyle(ControlStyles.SupportsTransparentBackColor, true);
            BackColor = Color.Transparent;
            Cursor = Cursors.SizeAll;
        }

        protected override void OnMouseDown(MouseEventArgs e)
        {
            base.OnMouseDown(e);
            if (e.Button != MouseButtons.Left)
            {
                return;
            }
            Form form = FindForm();
            if (form == null)
            {
                return;
            }
            Native.ReleaseCapture();
            Native.SendMessage(form.Handle, Native.WM_NCLBUTTONDOWN,
                (IntPtr)Native.HT_CAPTION, IntPtr.Zero);
        }
    }

    internal class WindowButton : Control
    {
        private readonly bool close;
        private bool hot;

        public WindowButton(bool close)
        {
            this.close = close;
            SetStyle(ControlStyles.AllPaintingInWmPaint
                | ControlStyles.UserPaint
                | ControlStyles.OptimizedDoubleBuffer, true);
            TabStop = false;
            Cursor = Cursors.Hand;
            Size = new Size(38, 28);
        }

        protected override void OnMouseEnter(EventArgs e)
        {
            hot = true;
            Invalidate();
            base.OnMouseEnter(e);
        }

        protected override void OnMouseLeave(EventArgs e)
        {
            hot = false;
            Invalidate();
            base.OnMouseLeave(e);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            if (hot)
            {
                using (var brush = new SolidBrush(close
                    ? Color.FromArgb(210, Theme.Red)
                    : Color.FromArgb(120, Theme.Blue)))
                {
                    e.Graphics.FillRectangle(brush, ClientRectangle);
                }
            }
            Color color = hot ? Color.White : Color.FromArgb(180, Theme.Muted);
            using (var pen = new Pen(color, 1.5F))
            {
                int cx = Width / 2;
                int cy = Height / 2;
                if (close)
                {
                    e.Graphics.DrawLine(pen, cx - 5, cy - 5, cx + 5, cy + 5);
                    e.Graphics.DrawLine(pen, cx + 5, cy - 5, cx - 5, cy + 5);
                }
                else
                {
                    e.Graphics.DrawLine(pen, cx - 6, cy + 2, cx + 6, cy + 2);
                }
            }
        }
    }

    internal class AccentButton : Control
    {
        private bool hot;
        private bool down;

        public Color AccentColor { get; set; }
        public bool Filled { get; set; }

        public AccentButton()
        {
            SetStyle(ControlStyles.AllPaintingInWmPaint
                | ControlStyles.UserPaint
                | ControlStyles.OptimizedDoubleBuffer
                | ControlStyles.SupportsTransparentBackColor
                | ControlStyles.Selectable, true);
            AccentColor = Theme.Red;
            Filled = true;
            BackColor = Color.Transparent;
            Font = Theme.Button;
            Cursor = Cursors.Hand;
            TabStop = true;
            Size = new Size(160, 44);
        }

        protected override void OnMouseEnter(EventArgs e)
        {
            hot = true;
            Invalidate();
            base.OnMouseEnter(e);
        }

        protected override void OnMouseLeave(EventArgs e)
        {
            hot = false;
            down = false;
            Invalidate();
            base.OnMouseLeave(e);
        }

        protected override void OnMouseDown(MouseEventArgs e)
        {
            if (e.Button == MouseButtons.Left)
            {
                down = true;
                Focus();
                Invalidate();
            }
            base.OnMouseDown(e);
        }

        protected override void OnMouseUp(MouseEventArgs e)
        {
            down = false;
            Invalidate();
            base.OnMouseUp(e);
        }

        protected override void OnEnabledChanged(EventArgs e)
        {
            Invalidate();
            base.OnEnabledChanged(e);
        }

        protected override void OnKeyDown(KeyEventArgs e)
        {
            if (e.KeyCode == Keys.Enter || e.KeyCode == Keys.Space)
            {
                OnClick(EventArgs.Empty);
                e.Handled = true;
            }
            base.OnKeyDown(e);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            var rect = new RectangleF(1F, 1F, Width - 2F, Height - 2F);
            Color accent = Enabled ? AccentColor : Color.FromArgb(66, 86, 104);
            if (down)
            {
                rect.Y += 1F;
            }

            using (var shadow = new SolidBrush(Color.FromArgb(120, 0, 3, 8)))
            {
                Hud.FillAngular(e.Graphics, new RectangleF(rect.X + 3F,
                    rect.Y + 4F, rect.Width, rect.Height), 9F, shadow);
            }

            if (Filled)
            {
                Color top = Enabled
                    ? (hot ? Lighten(accent, 30) : accent)
                    : Color.FromArgb(42, 53, 66);
                Color bottom = Enabled
                    ? (hot ? Lighten(accent, 8) : Darken(accent, 32))
                    : Color.FromArgb(28, 37, 48);
                using (var brush = new LinearGradientBrush(rect, top, bottom, 90F))
                {
                    Hud.FillAngular(e.Graphics, rect, 9F, brush);
                }
                using (var pen = new Pen(Color.FromArgb(hot ? 220 : 140,
                    Lighten(accent, 90)), 1F))
                {
                    Hud.DrawAngular(e.Graphics, rect, 9F, pen);
                }
                using (var pen = new Pen(Color.FromArgb(90, Color.White), 1F))
                {
                    e.Graphics.DrawLine(pen, rect.Left + 12F, rect.Top + 4F,
                        rect.Right - 12F, rect.Top + 4F);
                }
            }
            else
            {
                using (var brush = new SolidBrush(hot
                    ? Color.FromArgb(110, accent)
                    : Color.FromArgb(120, 4, 15, 25)))
                {
                    Hud.FillAngular(e.Graphics, rect, 9F, brush);
                }
                using (var pen = new Pen(Color.FromArgb(hot ? 235 : 150, accent),
                    1.2F))
                {
                    Hud.DrawAngular(e.Graphics, rect, 9F, pen);
                }
            }

            Color text = Enabled ? Color.White : Theme.Dim;
            Draw.Text(e.Graphics, Text, Font, text, ClientRectangle,
                TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter
                | TextFormatFlags.NoPrefix | TextFormatFlags.EndEllipsis);

            if (Focused)
            {
                using (var pen = new Pen(Color.FromArgb(165, Theme.Cyan), 1F))
                {
                    Hud.DrawAngular(e.Graphics, Rectangle.Inflate(ClientRectangle,
                        -5, -5), 6F, pen);
                }
            }
        }

        private static Color Lighten(Color color, int amount)
        {
            return Color.FromArgb(color.A,
                Math.Min(255, color.R + amount),
                Math.Min(255, color.G + amount),
                Math.Min(255, color.B + amount));
        }

        private static Color Darken(Color color, int amount)
        {
            return Color.FromArgb(color.A,
                Math.Max(0, color.R - amount),
                Math.Max(0, color.G - amount),
                Math.Max(0, color.B - amount));
        }
    }

    internal class FieldBox : Panel
    {
        private readonly TextBox box;

        public FieldBox()
        {
            SetStyle(ControlStyles.AllPaintingInWmPaint
                | ControlStyles.UserPaint
                | ControlStyles.OptimizedDoubleBuffer
                | ControlStyles.ResizeRedraw
                | ControlStyles.SupportsTransparentBackColor, true);
            BackColor = Color.Transparent;
            Height = 44;
            box = new TextBox
            {
                BorderStyle = BorderStyle.None,
                BackColor = Color.FromArgb(6, 19, 31),
                ForeColor = Theme.Text,
                Font = Theme.Body,
            };
            box.GotFocus += delegate { Invalidate(); };
            box.LostFocus += delegate { Invalidate(); };
            Controls.Add(box);
        }

        public new string Text
        {
            get { return box.Text; }
            set { box.Text = value; }
        }

        public string Cue
        {
            set
            {
                if (!string.IsNullOrEmpty(value))
                {
                    Native.SendMessage(box.Handle, Native.EM_SETCUEBANNER,
                        (IntPtr)1, value);
                }
            }
        }

        public new bool Enabled
        {
            get { return base.Enabled; }
            set
            {
                base.Enabled = value;
                if (box != null)
                {
                    box.Enabled = value;
                    box.ForeColor = value ? Theme.Text : Theme.Dim;
                }
            }
        }

        protected override void OnResize(EventArgs eventargs)
        {
            base.OnResize(eventargs);
            if (box == null)
            {
                return;
            }
            box.SetBounds(16, Math.Max(7, (Height - box.PreferredHeight) / 2),
                Math.Max(20, Width - 32), box.PreferredHeight);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            var rect = new RectangleF(1F, 1F, Width - 2F, Height - 2F);
            using (var brush = new SolidBrush(Color.FromArgb(226, 5, 17, 28)))
            {
                Hud.FillAngular(e.Graphics, rect, 7F, brush);
            }
            using (var pen = new Pen(box.Focused ? Theme.Cyan : Theme.Border,
                box.Focused ? 1.4F : 1F))
            {
                Hud.DrawAngular(e.Graphics, rect, 7F, pen);
            }
            using (var brush = new SolidBrush(box.Focused
                ? Theme.Cyan : Color.FromArgb(110, Theme.Blue)))
            {
                e.Graphics.FillRectangle(brush, 5, Height / 2 - 8, 2, 16);
            }
        }
    }

    internal class MenuOption : Control
    {
        private bool hot;

        public string IndexText { get; set; }
        public string TitleText { get; set; }
        public string SubtitleText { get; set; }
        public string DescriptionText { get; set; }
        public Color AccentColor { get; set; }
        public bool Selected { get; set; }

        public MenuOption()
        {
            SetStyle(ControlStyles.AllPaintingInWmPaint
                | ControlStyles.UserPaint
                | ControlStyles.OptimizedDoubleBuffer
                | ControlStyles.SupportsTransparentBackColor
                | ControlStyles.Selectable, true);
            BackColor = Color.Transparent;
            AccentColor = Theme.Red;
            Cursor = Cursors.Hand;
            TabStop = true;
            Size = new Size(480, 72);
        }

        protected override void OnMouseEnter(EventArgs e)
        {
            hot = true;
            Invalidate();
            base.OnMouseEnter(e);
        }

        protected override void OnMouseLeave(EventArgs e)
        {
            hot = false;
            Invalidate();
            base.OnMouseLeave(e);
        }

        protected override void OnMouseDown(MouseEventArgs e)
        {
            Focus();
            base.OnMouseDown(e);
        }

        protected override void OnEnabledChanged(EventArgs e)
        {
            Invalidate();
            base.OnEnabledChanged(e);
        }

        protected override void OnKeyDown(KeyEventArgs e)
        {
            if (e.KeyCode == Keys.Enter || e.KeyCode == Keys.Space)
            {
                OnClick(EventArgs.Empty);
                e.Handled = true;
            }
            base.OnKeyDown(e);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            var rect = new RectangleF(1F, 1F, Width - 2F, Height - 2F);
            Color accent = Enabled ? AccentColor : Color.FromArgb(70, 88, 104);
            int alpha = Selected ? 238 : (hot ? 228 : 200);
            Color fill = Color.FromArgb(alpha,
                Selected ? 8 : 5,
                Selected ? 27 : 15,
                Selected ? 43 : 25);
            if (!Enabled)
            {
                fill = Color.FromArgb(190, 5, 14, 22);
            }
            using (var brush = new LinearGradientBrush(rect, fill,
                Color.FromArgb(alpha, 3, 9, 16), 90F))
            {
                Hud.FillAngular(e.Graphics, rect, 12F, brush);
            }
            using (var pen = new Pen(Selected
                ? Color.FromArgb(235, accent)
                : Color.FromArgb(hot ? 185 : 110, Theme.Border),
                Selected ? 1.5F : 1F))
            {
                Hud.DrawAngular(e.Graphics, rect, 12F, pen);
            }

            if (Selected)
            {
                using (var brush = new SolidBrush(accent))
                {
                    e.Graphics.FillRectangle(brush, 15, 15, 3, Height - 30);
                }
                using (var brush = new LinearGradientBrush(
                    new RectangleF(18, 1, Width - 36, 2),
                    Color.FromArgb(0, accent), Color.FromArgb(200, accent), 0F))
                {
                    e.Graphics.FillRectangle(brush, 18, 1, Width - 36, 2);
                }
            }

            Color titleColor = Enabled
                ? (Selected ? Color.White : Color.FromArgb(218, 235, 248))
                : Theme.Dim;
            Draw.Text(e.Graphics, IndexText ?? "", Theme.Mono,
                Selected ? Color.FromArgb(220, accent) : Theme.Dim,
                new Rectangle(25, 12, 32, 18),
                TextFormatFlags.NoPrefix | TextFormatFlags.NoPadding);
            Draw.Text(e.Graphics, TitleText ?? "", Theme.Heading, titleColor,
                new Rectangle(58, 8, Width - 104, 22),
                TextFormatFlags.NoPrefix | TextFormatFlags.EndEllipsis);
            Draw.Text(e.Graphics, SubtitleText ?? "", Theme.Hud,
                Color.FromArgb(220, accent),
                new Rectangle(58, 30, Width - 104, 17),
                TextFormatFlags.NoPrefix | TextFormatFlags.EndEllipsis);
            if (!string.IsNullOrEmpty(DescriptionText))
            {
                Draw.Text(e.Graphics, DescriptionText, Theme.BodySmall,
                    Enabled ? Theme.Muted : Theme.Dim,
                    new Rectangle(58, 48, Width - 104, Height - 54),
                    TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix);
            }

            int chevronX = Width - 28;
            int chevronY = Height / 2;
            using (var pen = new Pen(Selected ? accent
                : Color.FromArgb(120, Theme.Muted), 1.4F))
            {
                e.Graphics.DrawLine(pen, chevronX - 4, chevronY - 5,
                    chevronX + 1, chevronY);
                e.Graphics.DrawLine(pen, chevronX + 1, chevronY,
                    chevronX - 4, chevronY + 5);
            }

            if (Focused)
            {
                using (var pen = new Pen(Color.FromArgb(145, Theme.Cyan), 1F))
                {
                    Hud.DrawAngular(e.Graphics, Rectangle.Inflate(ClientRectangle,
                        -5, -5), 8F, pen);
                }
            }
        }
    }

    internal class ProgressBarEx : Control
    {
        private readonly Timer timer;
        private float offset;

        public bool Marquee { get; set; }

        public ProgressBarEx()
        {
            SetStyle(ControlStyles.AllPaintingInWmPaint
                | ControlStyles.UserPaint
                | ControlStyles.OptimizedDoubleBuffer
                | ControlStyles.SupportsTransparentBackColor, true);
            BackColor = Color.Transparent;
            Height = 7;
            timer = new Timer();
            timer.Interval = 30;
            timer.Tick += delegate
            {
                offset += 0.018F;
                if (offset > 1F)
                {
                    offset = 0F;
                }
                Invalidate();
            };
        }

        public void Start()
        {
            Marquee = true;
            timer.Start();
            Invalidate();
        }

        public void Stop()
        {
            Marquee = false;
            timer.Stop();
            Invalidate();
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            var track = new RectangleF(0, 0, Width, Height);
            using (var brush = new SolidBrush(Color.FromArgb(210, 9, 24, 37)))
            {
                Hud.FillAngular(e.Graphics, track, 3F, brush);
            }
            using (var pen = new Pen(Color.FromArgb(100, Theme.Border)))
            {
                Hud.DrawAngular(e.Graphics, track, 3F, pen);
            }
            if (!Marquee)
            {
                return;
            }
            float segment = Math.Max(90F, Width * 0.28F);
            float x = offset * (Width + segment) - segment;
            var fill = new RectangleF(x, 0, segment, Height);
            using (var brush = new LinearGradientBrush(
                new RectangleF(0, 0, Math.Max(2, Width), Height),
                Theme.Cyan, Theme.Red, LinearGradientMode.Horizontal))
            {
                using (GraphicsPath clip = Hud.Angular(track, 3F))
                {
                    GraphicsState state = e.Graphics.Save();
                    e.Graphics.SetClip(clip);
                    e.Graphics.FillRectangle(brush, fill);
                    e.Graphics.Restore(state);
                }
            }
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing)
            {
                timer.Dispose();
            }
            base.Dispose(disposing);
        }
    }

    internal sealed class InfoSection
    {
        public string Title;
        public string[] Lines;
        public Color Accent;
    }

    internal class InfoPanel : Control
    {
        private readonly List<InfoSection> sections = new List<InfoSection>();

        public string HeaderText { get; set; }
        public string FooterText { get; set; }

        public InfoPanel()
        {
            SetStyle(ControlStyles.AllPaintingInWmPaint
                | ControlStyles.UserPaint
                | ControlStyles.OptimizedDoubleBuffer
                | ControlStyles.ResizeRedraw
                | ControlStyles.SupportsTransparentBackColor, true);
            BackColor = Color.Transparent;
        }

        public void Add(InfoSection section)
        {
            sections.Add(section);
            Invalidate();
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            var rect = new RectangleF(1F, 1F, Width - 2F, Height - 2F);
            using (var brush = new LinearGradientBrush(rect,
                Color.FromArgb(225, 6, 22, 36), Color.FromArgb(225, 3, 12, 21), 90F))
            {
                Hud.FillAngular(e.Graphics, rect, 16F, brush);
            }
            using (var pen = new Pen(Color.FromArgb(160, Theme.BorderHot)))
            {
                Hud.DrawAngular(e.Graphics, rect, 16F, pen);
            }
            Hud.Corners(e.Graphics, Rectangle.Round(rect), Theme.Cyan);

            int x = 24;
            int width = Width - 48;
            Draw.Text(e.Graphics, HeaderText ?? "", Theme.Hud, Theme.Cyan,
                new Rectangle(x, 19, width, 18),
                TextFormatFlags.NoPrefix | TextFormatFlags.NoPadding);
            using (var pen = new Pen(Color.FromArgb(110, Theme.BorderHot)))
            {
                e.Graphics.DrawLine(pen, x, 45, x + width, 45);
            }
            using (var brush = new Pen(Theme.Red, 2F))
            {
                e.Graphics.DrawLine(brush, x, 45, x + 46, 45);
            }

            int y = 62;
            foreach (InfoSection section in sections)
            {
                using (var brush = new SolidBrush(section.Accent))
                {
                    e.Graphics.FillRectangle(brush, x, y + 1, 3, 12);
                }
                Draw.Text(e.Graphics, section.Title, Theme.Hud, section.Accent,
                    new Rectangle(x + 10, y - 2, width - 10, 18),
                    TextFormatFlags.NoPrefix | TextFormatFlags.NoPadding);
                y += 21;
                foreach (string line in section.Lines)
                {
                    Size size = TextRenderer.MeasureText(line, Theme.BodySmall,
                        new Size(width - 4, 1000),
                        TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix);
                    Draw.Text(e.Graphics, line, Theme.BodySmall, Theme.Muted,
                        new Rectangle(x + 10, y, width - 10, size.Height + 2),
                        TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix);
                    y += size.Height + 2;
                }
                y += 14;
            }

            if (!string.IsNullOrEmpty(FooterText))
            {
                Draw.Text(e.Graphics, FooterText, Theme.Mono, Theme.Dim,
                    new Rectangle(x, Height - 28, width, 18),
                    TextFormatFlags.NoPrefix | TextFormatFlags.NoPadding);
            }
        }
    }

    internal sealed class Texts
    {
        public string WindowTitle;
        public string Brand;
        public string Subtitle;
        public string IsoLabel;
        public string IsoCue;
        public string OutLabel;
        public string OutCue;
        public string Browse;
        public string ModeLabel;
        public string ModeRuTitle;
        public string ModeRuSub;
        public string ModeRuHint;
        public string ModeOrigTitle;
        public string ModeOrigSub;
        public string ModeOrigHint;
        public string Install;
        public string Installing;
        public string StatusIdle;
        public string Done;
        public string ErrorStatus;
        public string IsoInvalid;
        public string OutInvalid;
        public string SuccessPrompt;
        public string ErrorPrompt;
        public string ClosingPrompt;
        public string BrowseIsoTitle;
        public string IsoFilter;
        public string BrowseOutDesc;
        public string RequirementsTitle;
        public string[] Requirements;
        public string PackageTitle;
        public string[] Package;
        public string LegalTitle;
        public string Legal;
        public string Footer;
        public string Log;
        public string LogTitle;
        public string LogOpen;
        public string LogClose;
        public string WarningTitle;
        public string ErrorTitle;
        public string Ok;
        public string Yes;
        public string No;
        public string LanguageTitle;
        public string LanguageSubtitle;
        public string LanguageRu;
        public string LanguageEn;
        public string LanguageRuSub;
        public string LanguageEnSub;
        public string HintSelect;
        public string Briefing;
        public string Version;

        public static readonly Texts Ru = new Texts
        {
            WindowTitle = "Transformers: Dark of the Moon — установка",
            Brand = "DOTM // УСТАНОВЩИК",
            Subtitle = "PC-порт и локализация",
            IsoLabel = "ISO ИГРЫ XBOX 360",
            IsoCue = "Укажите образ игры (TU0, .iso)",
            OutLabel = "ПАПКА УСТАНОВКИ",
            OutCue = "Пустая папка для игры",
            Browse = "ОБЗОР",
            ModeLabel = "ВЕРСИЯ ИГРЫ",
            ModeRuTitle = "РУССКАЯ ВЕРСИЯ",
            ModeRuSub = "ЛОКАЛИЗАЦИЯ",
            ModeRuHint = "Русский текст, шрифты и субтитры. PC-экран настроек и 60 FPS "
                + "работают в обеих версиях. Английский можно вернуть через SwitchLanguage.cmd.",
            ModeOrigTitle = "АНГЛИЙСКАЯ ВЕРСИЯ",
            ModeOrigSub = "ОРИГИНАЛЬНЫЕ ФАЙЛЫ",
            ModeOrigHint = "Стоковые языки игры: English, Deutsch, Français, "
                + "Español, Italiano. PC-экран настроек и 60 FPS включены. "
                + "Русского текста не будет.",
            Install = "УСТАНОВИТЬ",
            Installing = "УСТАНОВКА... ЭТО МОЖЕТ ЗАНЯТЬ НЕСКОЛЬКО МИНУТ.",
            StatusIdle = "Выберите ISO, папку и версию игры.",
            Done = "ГОТОВО.",
            ErrorStatus = "ОШИБКА УСТАНОВКИ.",
            IsoInvalid = "Укажите существующий ISO игры.",
            OutInvalid = "Укажите папку установки.",
            SuccessPrompt = "Установка завершена. Открыть папку с игрой?",
            ErrorPrompt = "Установка не завершилась. Журнал: ",
            ClosingPrompt = "Установка ещё идёт. Прервать?",
            BrowseIsoTitle = "Выберите образ игры",
            IsoFilter = "Образ Xbox 360 (*.iso)|*.iso|Все файлы (*.*)|*.*",
            BrowseOutDesc = "Выберите пустую папку для установки",
            RequirementsTitle = "СИСТЕМНЫЕ ТРЕБОВАНИЯ",
            Requirements = new[]
            {
                "Windows 10/11 x64",
                "Процессор с AVX (Haswell / Bulldozer или новее)",
                "Видеокарта с Direct3D 12 и Shader Model 6.0",
                "8 ГБ ОЗУ и около 10 ГБ свободного места",
                "Своя легальная копия игры, базовая версия TU0",
            },
            PackageTitle = "В ПАКЕТЕ",
            Package = new[]
            {
                "Готовый PC-порт и runtime-библиотеки",
                "Инструменты установки, portplan и ruplan",
                "Без ISO, default.xex и игровых файлов",
            },
            LegalTitle = "ПРАВОВАЯ ГРАНИЦА",
            Legal = "ISO и распакованные файлы остаются вашими локальными "
                + "производными файлами. Не распространяйте их и не выкладывайте "
                + "установленную игру.",
            Footer = "НЕОФИЦИАЛЬНЫЙ ФАНАТСКИЙ ПОРТ  //  v1.1.6",
            Log = "ЖУРНАЛ",
            LogTitle = "Журнал установки",
            LogOpen = "ОТКРЫТЬ ФАЙЛ ЖУРНАЛА",
            LogClose = "ЗАКРЫТЬ",
            WarningTitle = "Проверьте данные",
            ErrorTitle = "Ошибка",
            Ok = "OK",
            Yes = "ДА",
            No = "НЕТ",
            LanguageTitle = "ВЫБЕРИТЕ ЯЗЫК УСТАНОВЩИКА",
            LanguageSubtitle = "CHOOSE THE INSTALLER LANGUAGE",
            LanguageRu = "РУССКИЙ",
            LanguageEn = "ENGLISH",
            LanguageRuSub = "ЯЗЫК ИНТЕРФЕЙСА",
            LanguageEnSub = "INTERFACE LANGUAGE",
            HintSelect = "ВЫБЕРИТЕ ПУНКТ",
            Briefing = "СВОДКА",
            Version = "v1.1.6",
        };

        public static readonly Texts En = new Texts
        {
            WindowTitle = "Transformers: Dark of the Moon — Setup",
            Brand = "DOTM // INSTALLER",
            Subtitle = "PC port and localization",
            IsoLabel = "XBOX 360 GAME ISO",
            IsoCue = "Select your game image (TU0, .iso)",
            OutLabel = "INSTALL FOLDER",
            OutCue = "Empty folder for the game",
            Browse = "BROWSE",
            ModeLabel = "GAME VERSION",
            ModeRuTitle = "RUSSIAN VERSION",
            ModeRuSub = "LOCALIZATION",
            ModeRuHint = "Russian text, fonts and subtitles. The PC settings screen "
                + "and 60 FPS work in both versions. You can switch back with SwitchLanguage.cmd.",
            ModeOrigTitle = "ENGLISH VERSION",
            ModeOrigSub = "ORIGINAL FILES",
            ModeOrigHint = "Stock game languages: English, Deutsch, Français, "
                + "Español, Italiano. PC settings screen and 60 FPS included. "
                + "No Russian text.",
            Install = "INSTALL",
            Installing = "INSTALLING... THIS MAY TAKE SEVERAL MINUTES.",
            StatusIdle = "Choose the ISO, folder and game version.",
            Done = "DONE.",
            ErrorStatus = "INSTALLATION FAILED.",
            IsoInvalid = "Choose an existing game ISO.",
            OutInvalid = "Choose an install folder.",
            SuccessPrompt = "Installation complete. Open the game folder?",
            ErrorPrompt = "Installation failed. Log: ",
            ClosingPrompt = "Installation is still running. Abort?",
            BrowseIsoTitle = "Choose the game image",
            IsoFilter = "Xbox 360 image (*.iso)|*.iso|All files (*.*)|*.*",
            BrowseOutDesc = "Choose an empty folder for the installation",
            RequirementsTitle = "SYSTEM REQUIREMENTS",
            Requirements = new[]
            {
                "Windows 10/11 x64",
                "AVX-capable CPU (Haswell / Bulldozer or newer)",
                "Direct3D 12 GPU with Shader Model 6.0",
                "8 GB of RAM and about 10 GB of free space",
                "Your own legal copy, base TU0 version",
            },
            PackageTitle = "IN THIS PACKAGE",
            Package = new[]
            {
                "Prebuilt PC port and runtime libraries",
                "Setup tools, portplan and ruplan",
                "No ISO, default.xex or game files",
            },
            LegalTitle = "LEGAL BOUNDARY",
            Legal = "The ISO and extracted files remain your local derivative "
                + "files. Do not redistribute them or the installed game.",
            Footer = "UNOFFICIAL FAN PORT  //  v1.1.6",
            Log = "LOG",
            LogTitle = "Installation log",
            LogOpen = "OPEN LOG FILE",
            LogClose = "CLOSE",
            WarningTitle = "Check your input",
            ErrorTitle = "Error",
            Ok = "OK",
            Yes = "YES",
            No = "NO",
            LanguageTitle = "CHOOSE THE INSTALLER LANGUAGE",
            LanguageSubtitle = "ВЫБЕРИТЕ ЯЗЫК УСТАНОВЩИКА",
            LanguageRu = "РУССКИЙ",
            LanguageEn = "ENGLISH",
            LanguageRuSub = "INTERFACE LANGUAGE",
            LanguageEnSub = "INSTALLER INTERFACE LANGUAGE",
            HintSelect = "SELECT AN OPTION",
            Briefing = "BRIEFING",
            Version = "v1.1.6",
        };
    }

    internal sealed class LanguageForm : ThemedForm
    {
        public bool English { get; private set; }

        public LanguageForm()
        {
            ClientSize = new Size(1000, 620);
            Text = "Transformers: Dark of the Moon";

            var drag = new DragArea();
            drag.SetBounds(0, 0, ClientSize.Width, 74);
            Controls.Add(drag);

            var close = new WindowButton(true);
            close.SetBounds(ClientSize.Width - 48, 10, 38, 28);
            close.Click += delegate { DialogResult = DialogResult.Cancel; Close(); };
            Controls.Add(close);

            var ru = new MenuOption
            {
                IndexText = "01",
                TitleText = Texts.Ru.LanguageRu,
                SubtitleText = Texts.Ru.LanguageRuSub,
                AccentColor = Theme.Red,
                Selected = true,
                Location = new Point(250, 260),
                Size = new Size(500, 68),
            };
            ru.Click += delegate
            {
                English = false;
                DialogResult = DialogResult.OK;
                Close();
            };
            Controls.Add(ru);

            var en = new MenuOption
            {
                IndexText = "02",
                TitleText = Texts.En.LanguageEn,
                SubtitleText = Texts.En.LanguageEnSub,
                AccentColor = Theme.Blue,
                Location = new Point(250, 340),
                Size = new Size(500, 68),
            };
            en.Click += delegate
            {
                English = true;
                DialogResult = DialogResult.OK;
                Close();
            };
            Controls.Add(en);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            Hud.Logo(e.Graphics, Width / 2, 44, false);

            Draw.Text(e.Graphics, Texts.Ru.LanguageTitle, Theme.Hud,
                Theme.Text,
                new Rectangle(0, 196, Width, 18),
                TextFormatFlags.HorizontalCenter | TextFormatFlags.NoPrefix);
            Draw.Text(e.Graphics, Texts.Ru.LanguageSubtitle, Theme.BodySmall,
                Theme.Dim,
                new Rectangle(0, 214, Width, 18),
                TextFormatFlags.HorizontalCenter | TextFormatFlags.NoPrefix);

            Draw.Text(e.Graphics, "01  /  02", Theme.Mono, Theme.Dim,
                new Rectangle(250, 236, 500, 16),
                TextFormatFlags.NoPrefix | TextFormatFlags.NoPadding);

            Draw.Text(e.Graphics, Texts.Ru.HintSelect, Theme.Hud, Theme.Muted,
                new Rectangle(0, 448, Width, 18),
                TextFormatFlags.HorizontalCenter | TextFormatFlags.NoPrefix);
            Draw.Text(e.Graphics, "Transformers: Dark of the Moon  //  2011",
                Theme.Mono, Theme.Dim, new Rectangle(0, 556, Width, 18),
                TextFormatFlags.HorizontalCenter | TextFormatFlags.NoPrefix);
            Draw.Text(e.Graphics, "v1.1.6", Theme.Mono, Theme.Dim,
                new Rectangle(40, 556, 120, 18),
                TextFormatFlags.NoPrefix | TextFormatFlags.NoPadding);
        }
    }

    internal sealed class SetupForm : ThemedForm
    {
        private readonly Texts texts;
        private readonly FieldBox isoBox;
        private readonly FieldBox outBox;
        private readonly Label statusLabel;
        private readonly AccentButton installButton;
        private readonly ProgressBarEx progressBar;
        private readonly MenuOption modeRu;
        private readonly MenuOption modeOriginal;
        private readonly LinkLabel logLink;
        private readonly List<string> logLines = new List<string>();
        private LogForm logForm;
        private Process installProcess;
        private bool running;

        public SetupForm(bool english)
        {
            texts = english ? Texts.En : Texts.Ru;
            Text = texts.WindowTitle;
            ClientSize = new Size(1280, 720);
            MinimumSize = new Size(1280, 720);
            MaximumSize = new Size(1280, 720);

            var drag = new DragArea();
            drag.SetBounds(0, 0, ClientSize.Width - 100, 92);
            Controls.Add(drag);

            var close = new WindowButton(true);
            close.SetBounds(ClientSize.Width - 48, 10, 38, 28);
            close.Click += delegate { Close(); };
            Controls.Add(close);

            var minimize = new WindowButton(false);
            minimize.SetBounds(ClientSize.Width - 88, 10, 38, 28);
            minimize.Click += delegate { WindowState = FormWindowState.Minimized; };
            Controls.Add(minimize);

            var brand = new Label
            {
                Text = texts.Brand,
                Font = Theme.Hud,
                ForeColor = Theme.Cyan,
                BackColor = Color.Transparent,
                AutoSize = true,
                Location = new Point(56, 38),
            };
            Controls.Add(brand);

            AddSection("01", texts.IsoLabel, 56, 184);
            isoBox = new FieldBox
            {
                Location = new Point(56, 206),
                Size = new Size(552, 44),
                Cue = texts.IsoCue,
            };
            Controls.Add(isoBox);
            var isoButton = new AccentButton
            {
                Text = texts.Browse,
                Filled = false,
                AccentColor = Theme.BlueHot,
                Font = Theme.Hud,
                Location = new Point(616, 206),
                Size = new Size(88, 44),
            };
            isoButton.Click += delegate { BrowseIso(); };
            Controls.Add(isoButton);

            AddSection("02", texts.OutLabel, 56, 268);
            outBox = new FieldBox
            {
                Location = new Point(56, 290),
                Size = new Size(552, 44),
                Cue = texts.OutCue,
                Text = Path.Combine(Environment.GetFolderPath(
                    Environment.SpecialFolder.LocalApplicationData),
                    "Transformers Dark of the Moon"),
            };
            Controls.Add(outBox);
            var outButton = new AccentButton
            {
                Text = texts.Browse,
                Filled = false,
                AccentColor = Theme.BlueHot,
                Font = Theme.Hud,
                Location = new Point(616, 290),
                Size = new Size(88, 44),
            };
            outButton.Click += delegate { BrowseOut(); };
            Controls.Add(outButton);

            AddSection("03", texts.ModeLabel, 56, 354);
            modeRu = new MenuOption
            {
                IndexText = "A",
                TitleText = texts.ModeRuTitle,
                SubtitleText = texts.ModeRuSub,
                DescriptionText = texts.ModeRuHint,
                AccentColor = Theme.Red,
                Selected = true,
                Location = new Point(56, 376),
                Size = new Size(648, 76),
            };
            modeRu.Click += delegate { SelectMode(true); };
            Controls.Add(modeRu);

            modeOriginal = new MenuOption
            {
                IndexText = "B",
                TitleText = texts.ModeOrigTitle,
                SubtitleText = texts.ModeOrigSub,
                DescriptionText = texts.ModeOrigHint,
                AccentColor = Theme.BlueHot,
                Location = new Point(56, 462),
                Size = new Size(648, 76),
            };
            modeOriginal.Click += delegate { SelectMode(false); };
            Controls.Add(modeOriginal);

            installButton = new AccentButton
            {
                Text = texts.Install,
                AccentColor = Theme.Red,
                Location = new Point(56, 566),
                Size = new Size(282, 54),
            };
            installButton.Click += async delegate { await InstallAsync(); };
            Controls.Add(installButton);

            statusLabel = new Label
            {
                Text = texts.StatusIdle,
                Font = Theme.Hud,
                ForeColor = Theme.Muted,
                BackColor = Color.Transparent,
                AutoSize = false,
                Location = new Point(364, 574),
                Size = new Size(340, 40),
                TextAlign = ContentAlignment.MiddleLeft,
            };
            Controls.Add(statusLabel);

            progressBar = new ProgressBarEx
            {
                Location = new Point(56, 638),
                Size = new Size(648, 7),
            };
            Controls.Add(progressBar);

            logLink = new LinkLabel
            {
                Text = texts.Log,
                Font = Theme.Hud,
                LinkColor = Theme.Muted,
                ActiveLinkColor = Theme.Cyan,
                VisitedLinkColor = Theme.Muted,
                BackColor = Color.Transparent,
                AutoSize = true,
                Location = new Point(56, 654),
                LinkBehavior = LinkBehavior.HoverUnderline,
            };
            logLink.LinkClicked += delegate { ShowLog(); };
            Controls.Add(logLink);

            var footer = new Label
            {
                Text = texts.Footer,
                Font = Theme.Mono,
                ForeColor = Theme.Dim,
                BackColor = Color.Transparent,
                AutoSize = true,
                Location = new Point(56, 686),
            };
            Controls.Add(footer);

            var version = new Label
            {
                Text = "PC // " + texts.Version,
                Font = Theme.Mono,
                ForeColor = Theme.Dim,
                BackColor = Color.Transparent,
                AutoSize = true,
                Location = new Point(ClientSize.Width - 136, 686),
            };
            Controls.Add(version);

            var info = new InfoPanel
            {
                Location = new Point(744, 176),
                Size = new Size(480, 472),
                HeaderText = texts.Briefing,
                FooterText = "DOTM // " + texts.Version + "  //  NO GAME FILES",
            };
            info.Add(new InfoSection
            {
                Title = texts.RequirementsTitle,
                Lines = texts.Requirements,
                Accent = Theme.Cyan,
            });
            info.Add(new InfoSection
            {
                Title = texts.PackageTitle,
                Lines = texts.Package,
                Accent = Theme.BlueHot,
            });
            info.Add(new InfoSection
            {
                Title = texts.LegalTitle,
                Lines = new[] { texts.Legal },
                Accent = Theme.RedHot,
            });
            Controls.Add(info);

            FormClosing += OnClosing;
        }

        private void AddSection(string index, string text, int x, int y)
        {
            var label = new Label
            {
                Text = index + "  //  " + text,
                Font = Theme.Hud,
                ForeColor = Theme.Muted,
                BackColor = Color.Transparent,
                AutoSize = true,
                Location = new Point(x, y),
            };
            Controls.Add(label);
            var bar = new Panel
            {
                BackColor = Theme.Red,
                Location = new Point(x, y + 2),
                Size = new Size(3, 13),
            };
            Controls.Add(bar);
            label.Location = new Point(x + 12, y - 2);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            Hud.Logo(e.Graphics, Width / 2, 20, true);
            Draw.Text(e.Graphics, texts.Subtitle, Theme.BodySmall, Theme.Muted,
                new Rectangle(0, 126, Width, 18),
                TextFormatFlags.HorizontalCenter | TextFormatFlags.NoPrefix);

            using (var brush = new LinearGradientBrush(
                new Rectangle(724, 176, 1, 472),
                Color.FromArgb(0, Theme.Cyan),
                Color.FromArgb(150, Theme.Cyan), LinearGradientMode.Vertical))
            {
                e.Graphics.FillRectangle(brush, 724, 176, 1, 472);
            }
            using (var pen = new Pen(Color.FromArgb(80, Theme.BorderHot)))
            {
                e.Graphics.DrawLine(pen, 56, 676, 1224, 676);
            }
            Hud.Corners(e.Graphics, new Rectangle(28, 164, 1224, 500),
                Theme.BorderHot);
        }

        private void SelectMode(bool russian)
        {
            if (running)
            {
                return;
            }
            modeRu.Selected = russian;
            modeOriginal.Selected = !russian;
            modeRu.Invalidate();
            modeOriginal.Invalidate();
            statusLabel.ForeColor = Theme.Muted;
            statusLabel.Text = texts.StatusIdle;
        }

        private void BrowseIso()
        {
            using (var dialog = new OpenFileDialog())
            {
                dialog.Title = texts.BrowseIsoTitle;
                dialog.Filter = texts.IsoFilter;
                if (dialog.ShowDialog(this) == DialogResult.OK)
                {
                    isoBox.Text = dialog.FileName;
                }
            }
        }

        private void BrowseOut()
        {
            using (var dialog = new FolderBrowserDialog())
            {
                dialog.Description = texts.BrowseOutDesc;
                dialog.SelectedPath = outBox.Text;
                if (dialog.ShowDialog(this) == DialogResult.OK)
                {
                    outBox.Text = dialog.SelectedPath;
                }
            }
        }

        private async Task InstallAsync()
        {
            if (running)
            {
                return;
            }
            string iso = isoBox.Text.Trim();
            string destination = outBox.Text.Trim();
            if (iso.Length == 0 || !File.Exists(iso))
            {
                DialogForm.Warning(this, texts.WarningTitle, texts.IsoInvalid,
                    texts.Ok);
                return;
            }
            if (destination.Length == 0)
            {
                DialogForm.Warning(this, texts.WarningTitle, texts.OutInvalid,
                    texts.Ok);
                return;
            }
            string mode = modeOriginal.Selected ? "original" : "ru";

            running = true;
            installButton.Enabled = false;
            isoBox.Enabled = false;
            outBox.Enabled = false;
            modeRu.Enabled = false;
            modeOriginal.Enabled = false;
            logLines.Clear();
            progressBar.Start();
            statusLabel.ForeColor = Theme.Cyan;
            statusLabel.Text = texts.Installing;

            int code = await Task.Run(() => Setup.Run(iso, destination, mode,
                line => BeginInvoke((Action)delegate
                {
                    logLines.Add(line);
                    if (logForm != null && !logForm.IsDisposed)
                    {
                        logForm.Append(line);
                    }
                }),
                process => { installProcess = process; }));

            installProcess = null;
            if (IsDisposed)
            {
                return;
            }
            progressBar.Stop();
            running = false;
            installButton.Enabled = true;
            isoBox.Enabled = true;
            outBox.Enabled = true;
            modeRu.Enabled = true;
            modeOriginal.Enabled = true;

            if (code == 0)
            {
                statusLabel.ForeColor = Theme.Green;
                statusLabel.Text = texts.Done;
                if (DialogForm.Confirm(this, texts.WindowTitle,
                        texts.SuccessPrompt, texts.Yes, texts.No))
                {
                    Process.Start("explorer.exe",
                        "\"" + Path.GetFullPath(destination) + "\"");
                }
            }
            else
            {
                statusLabel.ForeColor = Theme.RedHot;
                statusLabel.Text = texts.ErrorStatus;
                DialogForm.Warning(this, texts.ErrorTitle,
                    texts.ErrorPrompt + Setup.LogPath, texts.Ok);
                ShowLog();
            }
        }

        private void ShowLog()
        {
            if (logForm == null || logForm.IsDisposed)
            {
                logForm = new LogForm(texts, Setup.LogPath);
                logForm.FormClosed += delegate { logForm = null; };
            }
            logForm.SetLines(logLines);
            logForm.Show(this);
            logForm.BringToFront();
        }

        private void OnClosing(object sender, FormClosingEventArgs e)
        {
            if (!running)
            {
                return;
            }
            if (!DialogForm.Confirm(this, texts.WindowTitle, texts.ClosingPrompt,
                    texts.Yes, texts.No))
            {
                e.Cancel = true;
                return;
            }
            try
            {
                Process process = installProcess;
                if (process != null && !process.HasExited)
                {
                    process.Kill();
                }
            }
            catch
            {
            }
        }
    }

    internal sealed class LogForm : ThemedForm
    {
        private readonly TextBox box;
        private readonly string path;

        public LogForm(Texts texts, string path)
        {
            this.path = path;
            Text = texts.LogTitle;
            ClientSize = new Size(960, 600);
            StartPosition = FormStartPosition.CenterParent;
            ShowInTaskbar = false;

            var drag = new DragArea();
            drag.SetBounds(0, 0, ClientSize.Width - 60, 66);
            Controls.Add(drag);

            var close = new WindowButton(true);
            close.SetBounds(ClientSize.Width - 48, 10, 38, 28);
            close.Click += delegate { Close(); };
            Controls.Add(close);

            var title = new Label
            {
                Text = texts.LogTitle.ToUpperInvariant(),
                Font = Theme.TitleSmall,
                ForeColor = Theme.Text,
                BackColor = Color.Transparent,
                AutoSize = true,
                Location = new Point(40, 34),
            };
            Controls.Add(title);

            var line = new Panel
            {
                BackColor = Theme.Red,
                Location = new Point(40, 68),
                Size = new Size(120, 2),
            };
            Controls.Add(line);

            box = new TextBox
            {
                Multiline = true,
                ReadOnly = true,
                ScrollBars = ScrollBars.Vertical,
                WordWrap = false,
                BackColor = Color.FromArgb(4, 14, 23),
                ForeColor = Color.FromArgb(186, 215, 234),
                Font = Theme.Mono,
                BorderStyle = BorderStyle.FixedSingle,
                Location = new Point(40, 88),
                Size = new Size(880, 418),
            };
            Controls.Add(box);

            var open = new AccentButton
            {
                Text = texts.LogOpen,
                Filled = false,
                AccentColor = Theme.BlueHot,
                Font = Theme.Hud,
                Location = new Point(40, 530),
                Size = new Size(220, 42),
            };
            open.Click += delegate
            {
                try
                {
                    Process.Start("notepad.exe", "\"" + path + "\"");
                }
                catch
                {
                }
            };
            Controls.Add(open);

            var ok = new AccentButton
            {
                Text = texts.LogClose,
                AccentColor = Theme.Red,
                Font = Theme.Hud,
                Location = new Point(780, 530),
                Size = new Size(140, 42),
            };
            ok.Click += delegate { Close(); };
            Controls.Add(ok);
        }

        public void Append(string line)
        {
            if (InvokeRequired)
            {
                BeginInvoke((Action)delegate { Append(line); });
                return;
            }
            box.AppendText(line + Environment.NewLine);
        }

        public void SetLines(IEnumerable<string> lines)
        {
            box.Clear();
            foreach (string line in lines)
            {
                box.AppendText(line + Environment.NewLine);
            }
            box.SelectionStart = box.TextLength;
            box.ScrollToCaret();
        }
    }

    internal sealed class DialogForm : ThemedForm
    {
        public DialogForm(string title, string message, string okText,
            bool error, bool yesNo, string yesText, string noText)
        {
            Text = title;
            ClientSize = new Size(640, 300);
            StartPosition = FormStartPosition.CenterParent;
            ShowInTaskbar = false;

            var drag = new DragArea();
            drag.SetBounds(0, 0, ClientSize.Width - 60, 64);
            Controls.Add(drag);

            var close = new WindowButton(true);
            close.SetBounds(ClientSize.Width - 48, 10, 38, 28);
            close.Click += delegate { DialogResult = DialogResult.Cancel; Close(); };
            Controls.Add(close);

            var accent = new Panel
            {
                BackColor = error ? Theme.Red : Theme.Blue,
                Location = new Point(38, 68),
                Size = new Size(3, 30),
            };
            Controls.Add(accent);

            var heading = new Label
            {
                Text = title.ToUpperInvariant(),
                Font = Theme.TitleSmall,
                ForeColor = Theme.Text,
                BackColor = Color.Transparent,
                AutoSize = true,
                Location = new Point(52, 66),
            };
            Controls.Add(heading);

            var text = new Label
            {
                Text = message,
                Font = Theme.Body,
                ForeColor = Theme.Muted,
                BackColor = Color.Transparent,
                AutoSize = false,
                Location = new Point(40, 118),
                Size = new Size(560, 106),
            };
            Controls.Add(text);

            if (yesNo)
            {
                var no = new AccentButton
                {
                    Text = noText,
                    Filled = false,
                    AccentColor = Theme.Muted,
                    Font = Theme.Hud,
                    Location = new Point(342, 238),
                    Size = new Size(116, 42),
                };
                no.Click += delegate { DialogResult = DialogResult.No; Close(); };
                Controls.Add(no);

                var yes = new AccentButton
                {
                    Text = yesText,
                    AccentColor = error ? Theme.Red : Theme.Blue,
                    Font = Theme.Hud,
                    Location = new Point(470, 238),
                    Size = new Size(116, 42),
                };
                yes.Click += delegate { DialogResult = DialogResult.Yes; Close(); };
                Controls.Add(yes);
            }
            else
            {
                var ok = new AccentButton
                {
                    Text = okText,
                    AccentColor = error ? Theme.Red : Theme.Blue,
                    Font = Theme.Hud,
                    Location = new Point(460, 238),
                    Size = new Size(126, 42),
                };
                ok.Click += delegate { DialogResult = DialogResult.OK; Close(); };
                Controls.Add(ok);
            }
        }

        public static bool Confirm(IWin32Window owner, string title, string message,
            string yes, string no)
        {
            using (var dialog = new DialogForm(title, message, null, false, true,
                yes, no))
            {
                return dialog.ShowDialog(owner) == DialogResult.Yes;
            }
        }

        public static void Warning(IWin32Window owner, string title, string message,
            string ok)
        {
            using (var dialog = new DialogForm(title, message, ok, false, false,
                null, null))
            {
                dialog.ShowDialog(owner);
            }
        }

        public static void Error(IWin32Window owner, string title, string message,
            string ok)
        {
            using (var dialog = new DialogForm(title, message, ok, true, false,
                null, null))
            {
                dialog.ShowDialog(owner);
            }
        }
    }

    internal static class Setup
    {
        public static string LogPath
        {
            get { return Path.Combine(Path.GetTempPath(), "DotmSetup.log"); }
        }

        public static void ResetLog()
        {
            try
            {
                File.WriteAllText(LogPath, "", new UTF8Encoding(false));
            }
            catch (IOException)
            {
            }
            catch (UnauthorizedAccessException)
            {
            }
        }

        public static void Log(string line)
        {
            try
            {
                File.AppendAllText(LogPath, line + Environment.NewLine,
                    new UTF8Encoding(false));
            }
            catch (IOException)
            {
            }
            catch (UnauthorizedAccessException)
            {
            }
        }

        public static string FindPayload()
        {
            string baseDir = AppDomain.CurrentDomain.BaseDirectory;
            string[] candidates =
            {
                Path.Combine(baseDir, "payload"),
                Path.Combine(baseDir, "..", "payload"),
                Path.Combine(Environment.CurrentDirectory, "payload"),
            };
            foreach (string candidate in candidates)
            {
                string full = Path.GetFullPath(candidate);
                bool hasPort = File.Exists(Path.Combine(full, "port",
                    "transformers_dotm.exe"));
                bool hasBuilder = File.Exists(Path.Combine(full, "tools", "builder",
                    "build_game.py"));
                bool hasPython = File.Exists(Path.Combine(full, "python", "python.exe"));
                bool hasRuplan = File.Exists(Path.Combine(full, "ruplan",
                    "manifest.json"));
                bool hasPortplan = File.Exists(Path.Combine(full, "portplan",
                    "manifest.json"));
                bool hasData = (hasRuplan && hasPortplan)
                    || File.Exists(Path.Combine(full, "pack", "manifest.json"));
                if (hasPort && hasBuilder && hasPython && hasData)
                {
                    return full;
                }
            }
            return null;
        }

        public static int Run(string iso, string destination, string mode,
            Action<string> progress)
        {
            return Run(iso, destination, mode, progress, null);
        }

        public static int Run(string iso, string destination, string mode,
            Action<string> progress, Action<Process> started)
        {
            if (mode != "ru" && mode != "original")
            {
                return 2;
            }
            ResetLog();
            Log("DOTM setup");
            Log("mode: " + mode);
            Log("iso: " + Path.GetFullPath(iso));
            Log("destination: " + Path.GetFullPath(destination));

            if (!File.Exists(iso))
            {
                return Fail("ISO not found: " + iso, progress);
            }
            string destinationFull = Path.GetFullPath(destination);
            if (Directory.Exists(destinationFull)
                && Directory.GetFileSystemEntries(destinationFull).Length != 0)
            {
                return Fail("Destination folder is not empty: " + destinationFull,
                    progress);
            }

            string payload = FindPayload();
            if (payload == null)
            {
                return Fail("payload folder not found next to the setup", progress);
            }

            string python = Path.Combine(payload, "python", "python.exe");
            string builder = Path.Combine(payload, "tools", "builder",
                "build_game.py");
            string ruplan = Path.Combine(payload, "ruplan");
            string portplan = Path.Combine(payload, "portplan");
            string pack = Path.Combine(payload, "pack");
            string port = Path.Combine(payload, "port");
            string language = mode == "original" ? "1" : "12";

            var args = new List<string>();
            args.Add(Quote(builder));
            args.Add("install");
            args.Add("--iso");
            args.Add(Quote(iso));
            args.Add("--out");
            args.Add(Quote(destinationFull));
            args.Add("--mode");
            args.Add(mode);
            if (File.Exists(Path.Combine(portplan, "manifest.json")))
            {
                args.Add("--portplan");
                args.Add(Quote(portplan));
            }
            if (File.Exists(Path.Combine(ruplan, "manifest.json")))
            {
                args.Add("--ruplan");
                args.Add(Quote(ruplan));
            }
            else
            {
                args.Add("--pack");
                args.Add(Quote(pack));
            }
            args.Add("--port-dir");
            args.Add(Quote(port));
            args.Add("--no-runtime");
            args.Add("--language");
            args.Add(language);

            var info = new ProcessStartInfo
            {
                FileName = python,
                Arguments = string.Join(" ", args.ToArray()),
                WorkingDirectory = payload,
                UseShellExecute = false,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                CreateNoWindow = true,
                StandardOutputEncoding = Encoding.UTF8,
                StandardErrorEncoding = Encoding.UTF8,
            };
            info.EnvironmentVariables.Remove("PYTHONHOME");
            info.EnvironmentVariables.Remove("PYTHONPATH");
            info.EnvironmentVariables["PYTHONUTF8"] = "1";
            info.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
            info.EnvironmentVariables["PYTHONUNBUFFERED"] = "1";
            info.EnvironmentVariables["PYTHONDONTWRITEBYTECODE"] = "1";

            Log("> " + info.FileName + " " + info.Arguments);
            try
            {
                using (var process = new Process { StartInfo = info })
                {
                    process.OutputDataReceived += delegate(object sender,
                        DataReceivedEventArgs e)
                    {
                        if (e.Data != null)
                        {
                            Log(e.Data);
                            if (progress != null)
                            {
                                progress(e.Data);
                            }
                        }
                    };
                    process.ErrorDataReceived += delegate(object sender,
                        DataReceivedEventArgs e)
                    {
                        if (e.Data != null)
                        {
                            Log(e.Data);
                            if (progress != null)
                            {
                                progress(e.Data);
                            }
                        }
                    };
                    process.Start();
                    if (started != null)
                    {
                        started(process);
                    }
                    process.BeginOutputReadLine();
                    process.BeginErrorReadLine();
                    process.WaitForExit();
                    if (process.ExitCode != 0)
                    {
                        Log("RESULT: FAIL");
                        return process.ExitCode;
                    }
                }
            }
            catch (Exception ex)
            {
                return Fail(ex.Message, progress);
            }

            Log("RESULT: OK");
            if (progress != null)
            {
                progress("RESULT: OK");
            }
            return 0;
        }

        private static int Fail(string message, Action<string> progress)
        {
            Log("error: " + message);
            Log("RESULT: FAIL");
            if (progress != null)
            {
                progress("error: " + message);
            }
            return 1;
        }

        private static string Quote(string value)
        {
            if (value.Length != 0 && value.IndexOfAny(new[] { ' ', '\t', '"' }) < 0)
            {
                return value;
            }
            var result = new StringBuilder("\"");
            int slashes = 0;
            foreach (char c in value)
            {
                if (c == '\\')
                {
                    slashes++;
                    continue;
                }
                if (c == '"')
                {
                    result.Append('\\', slashes * 2 + 1);
                    result.Append('"');
                }
                else
                {
                    result.Append('\\', slashes);
                    result.Append(c);
                }
                slashes = 0;
            }
            result.Append('\\', slashes * 2);
            result.Append('"');
            return result.ToString();
        }
    }
}
