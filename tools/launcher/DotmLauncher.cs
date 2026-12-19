using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

namespace DotmLauncher {
    internal static class Program {
        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        private static extern IntPtr CreateJobObject(IntPtr attributes, string name);

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool SetInformationJobObject(
            IntPtr job, int infoClass, IntPtr info, uint length);

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);

        [StructLayout(LayoutKind.Sequential)]
        private struct JobBasicLimitInformation {
            public long PerProcessUserTimeLimit;
            public long PerJobUserTimeLimit;
            public uint LimitFlags;
            public UIntPtr MinimumWorkingSetSize;
            public UIntPtr MaximumWorkingSetSize;
            public uint ActiveProcessLimit;
            public UIntPtr Affinity;
            public uint PriorityClass;
            public uint SchedulingClass;
        }

        [StructLayout(LayoutKind.Sequential)]
        private struct IoCounters {
            public ulong ReadOperationCount;
            public ulong WriteOperationCount;
            public ulong OtherOperationCount;
            public ulong ReadTransferCount;
            public ulong WriteTransferCount;
            public ulong OtherTransferCount;
        }

        [StructLayout(LayoutKind.Sequential)]
        private struct JobExtendedLimitInformation {
            public JobBasicLimitInformation BasicLimitInformation;
            public IoCounters IoInfo;
            public UIntPtr ProcessMemoryLimit;
            public UIntPtr JobMemoryLimit;
            public UIntPtr PeakProcessMemoryUsed;
            public UIntPtr PeakJobMemoryUsed;
        }

        private const uint JobObjectExtendedLimitInformation = 9;
        private const uint JobObjectLimitKillOnJobClose = 0x2000;

        private static string ExeDir() {
            string dir = AppDomain.CurrentDomain.BaseDirectory;
            return dir.TrimEnd('\\', '/');
        }

        private static string DefaultDataDir() {
            return Path.Combine(ExeDir(), "recompdata");
        }

        private static string QuoteArgument(string arg) {
            if (arg.Length == 0) {
                return "\"\"";
            }
            bool needsQuotes = arg.IndexOfAny(new char[] { ' ', '\t', '\n', '\v', '"' }) >= 0;
            if (!needsQuotes) {
                return arg;
            }
            StringBuilder result = new StringBuilder();
            result.Append('"');
            int backslashes = 0;
            foreach (char c in arg) {
                if (c == '\\') {
                    backslashes++;
                } else if (c == '"') {
                    result.Append('\\', backslashes * 2 + 1);
                    result.Append('"');
                    backslashes = 0;
                } else {
                    if (backslashes > 0) {
                        result.Append('\\', backslashes);
                        backslashes = 0;
                    }
                    result.Append(c);
                }
            }
            if (backslashes > 0) {
                result.Append('\\', backslashes * 2);
            }
            result.Append('"');
            return result.ToString();
        }

        private static void CopyBytes(Stream source, Stream target) {
            byte[] buffer = new byte[8192];
            try {
                while (true) {
                    int read = source.Read(buffer, 0, buffer.Length);
                    if (read <= 0) {
                        break;
                    }
                    target.Write(buffer, 0, read);
                    target.Flush();
                }
            } catch (IOException) {
            } catch (ObjectDisposedException) {
            }
        }

        private static int RunPrepare(string[] args) {
            string dir = ExeDir();
            string python = Path.Combine(dir, "python", "python.exe");
            string script = Path.Combine(dir, "tools", "builder", "recomp_prepare.py");
            if (!File.Exists(python)) {
                Console.Error.WriteLine("The bundled Python runtime is missing (python\\python.exe). Re-download the release archive.");
                return 2;
            }
            if (!File.Exists(script)) {
                Console.Error.WriteLine("The setup script is missing (tools\\builder\\recomp_prepare.py). Re-download the release archive.");
                return 2;
            }

            StringBuilder command = new StringBuilder();
            command.Append(QuoteArgument(script));
            foreach (string arg in args) {
                command.Append(' ');
                command.Append(QuoteArgument(arg));
            }

            ProcessStartInfo info = new ProcessStartInfo();
            info.FileName = python;
            info.Arguments = command.ToString();
            info.WorkingDirectory = dir;
            info.UseShellExecute = false;
            info.CreateNoWindow = true;
            info.RedirectStandardInput = true;
            info.RedirectStandardOutput = true;
            info.RedirectStandardError = true;
            info.EnvironmentVariables["PYTHONUTF8"] = "1";
            info.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
            info.EnvironmentVariables["PYTHONUNBUFFERED"] = "1";
            info.EnvironmentVariables["PYTHONDONTWRITEBYTECODE"] = "1";
            info.EnvironmentVariables.Remove("PYTHONHOME");
            info.EnvironmentVariables.Remove("PYTHONPATH");
            info.EnvironmentVariables.Remove("PYTHONSTARTUP");

            using (Process process = new Process()) {
                process.StartInfo = info;
                try {
                    process.Start();
                } catch (Exception error) {
                    Console.Error.WriteLine("Could not start the setup script: " + error.Message);
                    return 2;
                }
                try {
                    process.StandardInput.Close();
                } catch (IOException) {
                }
                Stream stdout = Console.OpenStandardOutput();
                Stream stderr = Console.OpenStandardError();
                Thread errThread = new Thread(delegate() {
                    CopyBytes(process.StandardError.BaseStream, stderr);
                });
                errThread.IsBackground = true;
                errThread.Start();
                CopyBytes(process.StandardOutput.BaseStream, stdout);
                process.WaitForExit();
                errThread.Join();
                try {
                    stdout.Flush();
                    stderr.Flush();
                } catch (IOException) {
                }
                return process.ExitCode;
            }
        }

        private static int RunPlay(string data, string[] extra) {
            data = Path.GetFullPath(data);
            string gameDir = Path.Combine(data, "game");
            string binDir = Path.Combine(gameDir, "Binaries");
            string exe = Path.Combine(binDir, "transformers_dotm.exe");
            if (!File.Exists(exe)) {
                Console.Error.WriteLine("The game is not installed yet. Run Set Up in RecompLauncher first.");
                return 3;
            }
            string logDir = Path.Combine(data, "logs");
            string userDir = Path.Combine(data, "user");
            string cacheDir = Path.Combine(data, "cache");
            try {
                Directory.CreateDirectory(logDir);
                Directory.CreateDirectory(userDir);
                Directory.CreateDirectory(cacheDir);
            } catch (Exception error) {
                Console.Error.WriteLine("Could not create the data folders: " + error.Message);
                return 3;
            }
            string config = Path.Combine(binDir, "transformers_dotm.toml");

            StringBuilder command = new StringBuilder();
            foreach (string arg in extra) {
                command.Append(QuoteArgument(arg));
                command.Append(' ');
            }
            command.Append(QuoteArgument("--app.root=" + binDir));
            command.Append(' ');
            command.Append(QuoteArgument("--game_data_root=" + gameDir));
            command.Append(' ');
            command.Append(QuoteArgument("--config_file=" + config));
            command.Append(' ');
            command.Append(QuoteArgument("--user_data_root=" + userDir));
            command.Append(' ');
            command.Append(QuoteArgument("--cache_root=" + cacheDir));
            command.Append(' ');
            command.Append(QuoteArgument("--app.log_root=" + logDir));

            ProcessStartInfo info = new ProcessStartInfo();
            info.FileName = exe;
            info.Arguments = command.ToString();
            info.WorkingDirectory = binDir;
            info.UseShellExecute = false;

            IntPtr job = IntPtr.Zero;
            using (Process process = new Process()) {
                process.StartInfo = info;
                try {
                    process.Start();
                } catch (Exception error) {
                    Console.Error.WriteLine("Could not start the game: " + error.Message);
                    return 3;
                }
                try {
                    job = CreateProcessJob(process);
                } catch (Exception) {
                    job = IntPtr.Zero;
                }
                process.WaitForExit();
                int code = process.ExitCode;
                if (job != IntPtr.Zero) {
                    CloseHandle(job);
                }
                return code;
            }
        }

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool CloseHandle(IntPtr handle);

        private static IntPtr CreateProcessJob(Process process) {
            IntPtr job = CreateJobObject(IntPtr.Zero, null);
            if (job == IntPtr.Zero) {
                return IntPtr.Zero;
            }
            JobExtendedLimitInformation limits = new JobExtendedLimitInformation();
            limits.BasicLimitInformation.LimitFlags = JobObjectLimitKillOnJobClose;
            int size = Marshal.SizeOf(typeof(JobExtendedLimitInformation));
            IntPtr memory = Marshal.AllocHGlobal(size);
            try {
                Marshal.StructureToPtr(limits, memory, false);
                if (!SetInformationJobObject(job, (int)JobObjectExtendedLimitInformation, memory, (uint)size)) {
                    CloseHandle(job);
                    return IntPtr.Zero;
                }
            } finally {
                Marshal.FreeHGlobal(memory);
            }
            if (!AssignProcessToJobObject(job, process.Handle)) {
                CloseHandle(job);
                return IntPtr.Zero;
            }
            return job;
        }

        private static int Main(string[] args) {
            try {
                if (args.Length > 0 && args[0] == "--prepare") {
                    string[] rest = new string[args.Length - 1];
                    Array.Copy(args, 1, rest, 0, rest.Length);
                    return RunPrepare(rest);
                }
                if (args.Length > 0 && args[0] == "--play") {
                    int offset = 1;
                    string data = null;
                    if (offset < args.Length && !args[offset].StartsWith("--")) {
                        data = args[offset];
                        offset++;
                    }
                    if (data == null) {
                        data = Environment.GetEnvironmentVariable("RECOMPLAUNCHER_DATA");
                    }
                    if (string.IsNullOrEmpty(data)) {
                        data = DefaultDataDir();
                    }
                    string[] extra = new string[args.Length - offset];
                    Array.Copy(args, offset, extra, 0, extra.Length);
                    return RunPlay(data, extra);
                }
                string envData = Environment.GetEnvironmentVariable("RECOMPLAUNCHER_DATA");
                if (string.IsNullOrEmpty(envData)) {
                    envData = DefaultDataDir();
                }
                return RunPlay(envData, args);
            } catch (Exception error) {
                Console.Error.WriteLine("DOTM launcher failed: " + error.Message);
                return 1;
            }
        }
    }
}
