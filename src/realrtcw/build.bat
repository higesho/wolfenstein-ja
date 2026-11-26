@echo off
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul 2>nul
cd /d "%~dp0"
set O=..\build\release
set OUT=..\build\winmm.dll
set DEF=
set EXTRA=
if "%1"=="test" (
  set O=..\build\test
  set OUT=..\build\test\winmm.dll
  set DEF=/DRRJP_TEST
  set EXTRA=testio.c
)
if not exist ..\build mkdir ..\build
if not exist %O% mkdir %O%
if not exist ..\build\strings.bin echo.>..\build\strings.bin
if not exist ..\build\glyphmap.bin echo.>..\build\glyphmap.bin
if not exist ..\build\jp.pk3 echo.>..\build\jp.pk3
rc /nologo /fo %O%\rrtcw_jp.res rrtcw_jp.rc || exit /b 1
ml64 /nologo /c /Fo%O%\proxy_jmp.obj proxy_jmp.asm || exit /b 1
cl /nologo /O2 /MT /W3 /utf-8 /LD /D_CRT_SECURE_NO_WARNINGS %DEF% /Fo%O%\ proxy.c rrtcw_jp.c strings.c %EXTRA% %O%\proxy_jmp.obj %O%\rrtcw_jp.res /Fe%OUT% /link /DEF:winmm.def kernel32.lib user32.lib || exit /b 1
