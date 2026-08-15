Set sh = CreateObject("WScript.Shell")
dir = Left(WScript.ScriptFullName, InStrRev(WScript.ScriptFullName, "\"))
sh.CurrentDirectory = dir
sh.Run """" & dir & ".venv\Scripts\pythonw.exe"" -m codelore gui", 0, False