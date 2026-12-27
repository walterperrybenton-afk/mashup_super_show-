@echo off
setlocal
schtasks.exe /Create /SC DAILY /ST 20:00 /TN "VeraSophieNightlyDraft" /TR "C:\vera mashup show\run_sophie_draft.bat" /F
