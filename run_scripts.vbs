Set WshShell = CreateObject("WScript.Shell")

' Запуск батника скрытно
WshShell.Run """" & CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName) & "\run_scripts.bat"" /min", 0, False
