using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Text;
using System.Threading.Tasks;
using System.Windows.Forms;

[assembly: System.Reflection.AssemblyTitle("Transformers: Dark of the Moon Setup")]
[assembly: System.Reflection.AssemblyProduct("Transformers: Dark of the Moon")]
[assembly: System.Reflection.AssemblyVersion("1.1.0.0")]
[assembly: System.Reflection.AssemblyFileVersion("1.1.0.0")]

namespace DotmSetup
{
    internal static class Program
    {
        [STAThread]
        private static int Main(string[] args)
        {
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
            bool english;
            using (var picker = new LanguageForm())
            {
                if (picker.ShowDialog() != DialogResult.OK)
                {
                    return 0;
                }
                english = picker.English;
            }
            Application.Run(new SetupForm(english));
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
                || string.Equals(value, "orig", StringComparison.OrdinalIgnoreCase))
            {
                return "original";
            }
            return null;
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
                if (File.Exists(Path.Combine(full, "python", "python.exe"))
                    && File.Exists(Path.Combine(full, "tools", "builder", "build_game.py"))
                    && File.Exists(Path.Combine(full, "pack", "manifest.json"))
                    && File.Exists(Path.Combine(full, "port", "transformers_dotm.exe")))
                {
                    return full;
                }
            }
            return null;
        }

        public static int Run(string iso, string destination, string mode,
            Action<string> progress)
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
            if (Directory.Exists(destinationFull) && Directory.GetFileSystemEntries(destinationFull).Length != 0)
            {
                return Fail("Destination folder is not empty: " + destinationFull, progress);
            }

            string payload = FindPayload();
            if (payload == null)
            {
                return Fail("payload folder not found next to the setup", progress);
            }

            string python = Path.Combine(payload, "python", "python.exe");
            string builder = Path.Combine(payload, "tools", "builder", "build_game.py");
            string pack = Path.Combine(payload, "pack");
            string port = Path.Combine(payload, "port");
            string language = mode == "original" ? "1" : "12";

            var info = new ProcessStartInfo
            {
                FileName = python,
                Arguments = string.Join(" ", new[]
                {
                    Quote(builder), "install",
                    "--iso", Quote(iso),
                    "--out", Quote(destinationFull),
                    "--mode", mode,
                    "--pack", Quote(pack),
                    "--port-dir", Quote(port),
                    "--no-runtime",
                    "--language", language,
                }),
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
                    process.OutputDataReceived += delegate(object sender, DataReceivedEventArgs e)
                    {
                        if (e.Data != null)
                        {
                            Log(e.Data);
                            if (progress != null) progress(e.Data);
                        }
                    };
                    process.ErrorDataReceived += delegate(object sender, DataReceivedEventArgs e)
                    {
                        if (e.Data != null)
                        {
                            Log(e.Data);
                            if (progress != null) progress(e.Data);
                        }
                    };
                    process.Start();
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
            if (progress != null) progress("RESULT: OK");
            return 0;
        }

        private static int Fail(string message, Action<string> progress)
        {
            Log("error: " + message);
            Log("RESULT: FAIL");
            if (progress != null) progress("error: " + message);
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

    internal sealed class Texts
    {
        public string Title;
        public string DialogTitle;
        public string IsoLabel;
        public string Browse;
        public string OutLabel;
        public string Requirements;
        public string ModeLabel;
        public string ModeRu;
        public string ModeOriginal;
        public string ModeRuHint;
        public string ModeOriginalHint;
        public string Install;
        public string StatusIdle;
        public string Installing;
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
        public string ChooseLanguageText;

        public static readonly Texts Ru = new Texts
        {
            Title = "Transformers: Dark of the Moon — установка",
            DialogTitle = "Установка",
            IsoLabel = "ISO игры Xbox 360:",
            Browse = "Обзор...",
            OutLabel = "Папка установки:",
            Requirements = "Требуется: Windows 10/11 x64, процессор с AVX, видеокарта с Direct3D 12, "
                + "8 ГБ ОЗУ и около 10 ГБ свободного места.\r\n"
                + "Нужен ваш ISO игры Xbox 360 (TU0). Python, 7-Zip и Visual C++ "
                + "устанавливать не нужно — всё входит в установщик.",
            ModeLabel = "Режим установки:",
            ModeRu = "Русская локализация (рекомендуется)",
            ModeOriginal = "Оригинальные языки (стоковые файлы)",
            ModeRuHint = "Русский текст, шрифты, субтитры и PC-экран настроек. "
                + "Язык можно сменить через SwitchLanguage.cmd.",
            ModeOriginalHint = "Стоковые файлы игры: English, Deutsch, Français, Español, Italiano. "
                + "Русского языка не будет; в меню правится только логотип (1 байт).",
            Install = "Установить",
            StatusIdle = "Выберите образ игры, папку и режим установки.",
            Installing = "Установка... Это может занять несколько минут.",
            Done = "Готово.",
            ErrorStatus = "Ошибка установки.",
            IsoInvalid = "Укажите существующий ISO игры.",
            OutInvalid = "Укажите папку установки.",
            SuccessPrompt = "Установка завершена. Открыть папку с игрой?",
            ErrorPrompt = "Установка не завершилась. Подробности в ",
            ClosingPrompt = "Установка ещё идёт. Прервать?",
            BrowseIsoTitle = "Выберите образ игры",
            IsoFilter = "Образ Xbox 360 (*.iso)|*.iso|Все файлы (*.*)|*.*",
            BrowseOutDesc = "Выберите пустую папку для установки",
            ChooseLanguageText = "Выберите язык установщика",
        };

        public static readonly Texts En = new Texts
        {
            Title = "Transformers: Dark of the Moon — Setup",
            DialogTitle = "Setup",
            IsoLabel = "Xbox 360 game ISO:",
            Browse = "Browse...",
            OutLabel = "Install folder:",
            Requirements = "Requires: Windows 10/11 x64, an AVX CPU, a Direct3D 12 GPU, "
                + "8 GB of RAM and about 10 GB of free space.\r\n"
                + "You need your own Xbox 360 ISO (TU0). Python, 7-Zip and Visual C++ "
                + "are not required — everything is bundled.",
            ModeLabel = "Install mode:",
            ModeRu = "Russian localization (recommended)",
            ModeOriginal = "Original languages (stock files)",
            ModeRuHint = "Russian text, fonts, subtitles and the PC settings screen. "
                + "You can switch the language later with SwitchLanguage.cmd.",
            ModeOriginalHint = "Stock game files: English, Deutsch, Français, Español, Italiano. "
                + "No Russian; only the menu logo is fixed (1 byte).",
            Install = "Install",
            StatusIdle = "Choose the game image, install folder and mode.",
            Installing = "Installing... This may take several minutes.",
            Done = "Done.",
            ErrorStatus = "Installation failed.",
            IsoInvalid = "Choose an existing game ISO.",
            OutInvalid = "Choose an install folder.",
            SuccessPrompt = "Installation complete. Open the game folder?",
            ErrorPrompt = "Installation failed. Details: ",
            ClosingPrompt = "Installation is still running. Abort?",
            BrowseIsoTitle = "Choose the game image",
            IsoFilter = "Xbox 360 image (*.iso)|*.iso|All files (*.*)|*.*",
            BrowseOutDesc = "Choose an empty folder for installation",
            ChooseLanguageText = "Choose the installer language",
        };
    }

    internal sealed class LanguageForm : Form
    {
        public bool English { get; private set; }

        public LanguageForm()
        {
            Text = "Transformers: Dark of the Moon";
            ClientSize = new Size(400, 150);
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            MinimizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            Font = new Font("Segoe UI", 9F);

            var label = new Label
            {
                Text = "Выберите язык установщика\r\nChoose the installer language",
                Location = new Point(16, 16),
                Width = 368,
                Height = 40,
                TextAlign = ContentAlignment.MiddleCenter,
            };
            var ruButton = new Button
            {
                Text = "Русский",
                Location = new Point(52, 78),
                Width = 140,
                Height = 34,
                DialogResult = DialogResult.OK,
            };
            ruButton.Click += delegate { English = false; };
            var enButton = new Button
            {
                Text = "English",
                Location = new Point(208, 78),
                Width = 140,
                Height = 34,
                DialogResult = DialogResult.OK,
            };
            enButton.Click += delegate { English = true; };

            AcceptButton = ruButton;
            Controls.Add(label);
            Controls.Add(ruButton);
            Controls.Add(enButton);
        }
    }

    internal sealed class SetupForm : Form
    {
        private readonly Texts texts;
        private readonly TextBox isoBox;
        private readonly TextBox outBox;
        private readonly TextBox logBox;
        private readonly Label statusLabel;
        private readonly Label modeHint;
        private readonly Button installButton;
        private readonly ProgressBar progressBar;
        private readonly RadioButton modeRu;
        private readonly RadioButton modeOriginal;
        private bool running;

        public SetupForm(bool english)
        {
            texts = english ? Texts.En : Texts.Ru;
            Text = texts.Title;
            ClientSize = new Size(720, 620);
            MinimumSize = new Size(660, 580);
            StartPosition = FormStartPosition.CenterScreen;
            Font = new Font("Segoe UI", 9F);

            var isoLabel = new Label
            {
                Text = texts.IsoLabel,
                Location = new Point(16, 16),
                AutoSize = true,
            };
            isoBox = new TextBox
            {
                Location = new Point(16, 38),
                Width = 570,
                Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right,
            };
            var isoButton = new Button
            {
                Text = texts.Browse,
                Location = new Point(596, 36),
                Width = 108,
                Anchor = AnchorStyles.Top | AnchorStyles.Right,
            };
            isoButton.Click += delegate { BrowseIso(); };

            var outLabel = new Label
            {
                Text = texts.OutLabel,
                Location = new Point(16, 76),
                AutoSize = true,
            };
            outBox = new TextBox
            {
                Location = new Point(16, 98),
                Width = 570,
                Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right,
                Text = Path.Combine(Environment.GetFolderPath(
                    Environment.SpecialFolder.LocalApplicationData),
                    "Transformers Dark of the Moon"),
            };
            var outButton = new Button
            {
                Text = texts.Browse,
                Location = new Point(596, 96),
                Width = 108,
                Anchor = AnchorStyles.Top | AnchorStyles.Right,
            };
            outButton.Click += delegate { BrowseOut(); };

            var requirementsLabel = new Label
            {
                Text = texts.Requirements,
                Location = new Point(16, 132),
                MaximumSize = new Size(688, 0),
                AutoSize = true,
            };

            var modeLabel = new Label
            {
                Text = texts.ModeLabel,
                Location = new Point(16, 184),
                AutoSize = true,
            };
            modeRu = new RadioButton
            {
                Text = texts.ModeRu,
                Location = new Point(16, 204),
                AutoSize = true,
                Checked = true,
            };
            modeOriginal = new RadioButton
            {
                Text = texts.ModeOriginal,
                Location = new Point(16, 226),
                AutoSize = true,
            };
            modeHint = new Label
            {
                Text = texts.ModeRuHint,
                Location = new Point(36, 248),
                MaximumSize = new Size(668, 0),
                AutoSize = true,
                ForeColor = SystemColors.GrayText,
            };

            installButton = new Button
            {
                Text = texts.Install,
                Location = new Point(16, 296),
                Width = 140,
                Height = 32,
            };
            installButton.Click += async delegate { await InstallAsync(); };

            statusLabel = new Label
            {
                Text = texts.StatusIdle,
                Location = new Point(172, 304),
                AutoSize = true,
                Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right,
            };
            progressBar = new ProgressBar
            {
                Location = new Point(16, 338),
                Width = 688,
                Height = 18,
                Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right,
                Style = ProgressBarStyle.Marquee,
                MarqueeAnimationSpeed = 0,
            };
            logBox = new TextBox
            {
                Location = new Point(16, 368),
                Width = 688,
                Height = 236,
                Anchor = AnchorStyles.Top | AnchorStyles.Bottom | AnchorStyles.Left | AnchorStyles.Right,
                Multiline = true,
                ReadOnly = true,
                ScrollBars = ScrollBars.Vertical,
                WordWrap = false,
                BackColor = Color.White,
                Font = new Font("Consolas", 8.5F),
            };

            Controls.Add(isoLabel);
            Controls.Add(isoBox);
            Controls.Add(isoButton);
            Controls.Add(outLabel);
            Controls.Add(outBox);
            Controls.Add(outButton);
            Controls.Add(requirementsLabel);
            Controls.Add(modeLabel);
            Controls.Add(modeRu);
            Controls.Add(modeOriginal);
            Controls.Add(modeHint);
            Controls.Add(installButton);
            Controls.Add(statusLabel);
            Controls.Add(progressBar);
            Controls.Add(logBox);

            modeRu.CheckedChanged += delegate { UpdateModeHint(); };
            modeOriginal.CheckedChanged += delegate { UpdateModeHint(); };
            FormClosing += OnClosing;
        }

        private void UpdateModeHint()
        {
            if (modeHint == null)
            {
                return;
            }
            modeHint.Text = modeOriginal.Checked ? texts.ModeOriginalHint : texts.ModeRuHint;
            if (!running && statusLabel != null)
            {
                statusLabel.Text = texts.StatusIdle;
            }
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
                MessageBox.Show(this, texts.IsoInvalid, texts.DialogTitle,
                    MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            if (destination.Length == 0)
            {
                MessageBox.Show(this, texts.OutInvalid, texts.DialogTitle,
                    MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            string mode = modeOriginal.Checked ? "original" : "ru";

            running = true;
            installButton.Enabled = false;
            isoBox.Enabled = false;
            outBox.Enabled = false;
            modeRu.Enabled = false;
            modeOriginal.Enabled = false;
            progressBar.MarqueeAnimationSpeed = 30;
            statusLabel.Text = texts.Installing;
            logBox.Clear();

            int code = await Task.Run(() => Setup.Run(iso, destination, mode,
                line => BeginInvoke((Action)delegate
                {
                    logBox.AppendText(line + Environment.NewLine);
                    logBox.SelectionStart = logBox.TextLength;
                    logBox.ScrollToCaret();
                })));

            progressBar.MarqueeAnimationSpeed = 0;
            running = false;
            installButton.Enabled = true;
            isoBox.Enabled = true;
            outBox.Enabled = true;
            modeRu.Enabled = true;
            modeOriginal.Enabled = true;

            if (code == 0)
            {
                statusLabel.Text = texts.Done;
                if (MessageBox.Show(this, texts.SuccessPrompt, texts.DialogTitle,
                        MessageBoxButtons.YesNo, MessageBoxIcon.Information) == DialogResult.Yes)
                {
                    Process.Start("explorer.exe", "\"" + Path.GetFullPath(destination) + "\"");
                }
            }
            else
            {
                statusLabel.Text = texts.ErrorStatus;
                MessageBox.Show(this, texts.ErrorPrompt + Setup.LogPath,
                    texts.DialogTitle, MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }

        private void OnClosing(object sender, FormClosingEventArgs e)
        {
            if (!running)
            {
                return;
            }
            if (MessageBox.Show(this, texts.ClosingPrompt, texts.DialogTitle,
                    MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes)
            {
                e.Cancel = true;
            }
        }
    }
}
