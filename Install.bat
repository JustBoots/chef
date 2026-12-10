
@echo off
setlocal EnableExtensions

title Chef Terminal Installer

set "REPO=https://github.com/JustBoots/chef"
set "INSTALL_ROOT=C:\"
set "INSTALL_DIR=C:\Chef"
set "PYTHON_EXE="

echo.
echo  ==========================================
echo           CHEF TERMINAL INSTALLER
echo  ==========================================
echo.
echo  This installer will download Chef Terminal,
echo  install its requirements and configure
echo  Windows shortcuts and Explorer integration.
echo.
echo  Default installation: C:\Chef
echo.

set /p "INSTALL_ROOT=Installation drive or root [C:\]: "

if not defined INSTALL_ROOT set "INSTALL_ROOT=C:\"

if "%INSTALL_ROOT:~-1%"=="\" (
    set "INSTALL_DIR=%INSTALL_ROOT%Chef"
) else (
    set "INSTALL_DIR=%INSTALL_ROOT%\Chef"
)

echo.
echo  Installation directory:
echo  %INSTALL_DIR%
echo.

choice /c YN /m "Continue with this location"
if errorlevel 2 goto CANCEL

echo.
echo  [1/6] Checking Git...

where git >nul 2>&1
if errorlevel 1 (
    echo.
    echo  ERROR: Git was not found.
    echo  Install Git from https://git-scm.com/
    pause
    exit /b 1
)

echo  Git found.

echo.
echo  [2/6] Checking Python...

for /f "delims=" %%P in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do (
    set "PYTHON_EXE=%%P"
)

if not defined PYTHON_EXE (
    for /f "delims=" %%P in ('python -c "import sys; print(sys.executable)" 2^>nul') do (
        set "PYTHON_EXE=%%P"
    )
)

if not defined PYTHON_EXE (
    echo.
    echo  ERROR: Python 3 was not found.
    echo  Install Python from https://www.python.org/
    pause
    exit /b 1
)

echo  Python found:
echo  %PYTHON_EXE%

echo.
echo  [3/6] Downloading Chef...

if exist "%INSTALL_DIR%\.git" (
    echo  Existing Chef installation detected.
    echo  Updating repository...

    git -C "%INSTALL_DIR%" pull --ff-only
    if errorlevel 1 (
        echo.
        echo  ERROR: Could not update Chef.
        echo  Your existing installation has not been removed.
        pause
        exit /b 1
    )
) else (
    if exist "%INSTALL_DIR%" (
        echo.
        echo  ERROR: The installation directory already exists
        echo  and is not a Git repository:
        echo  %INSTALL_DIR%
        echo.
        echo  Choose another location or move the existing folder.
        pause
        exit /b 1
    )

    for %%D in ("%INSTALL_DIR%") do (
        if not exist "%%~dpD" mkdir "%%~dpD"
    )

    git clone "%REPO%" "%INSTALL_DIR%"
    if errorlevel 1 (
        echo.
        echo  ERROR: Failed to download Chef.
        pause
        exit /b 1
    )
)

echo.
echo  [4/6] Validating installation...

if not exist "%INSTALL_DIR%\chef.py" (
    echo.
    echo  ERROR: chef.py was not found.
    pause
    exit /b 1
)

if not exist "%INSTALL_DIR%\install.py" (
    echo.
    echo  ERROR: install.py was not found.
    pause
    exit /b 1
)

if not exist "%INSTALL_DIR%\Uninstall-Chef.ps1" (
    echo.
    echo  ERROR: Uninstall-Chef.ps1 was not found.
    echo  Make sure the uninstaller is included in the GitHub repository.
    pause
    exit /b 1
)

echo  Required files found.

echo.
echo  [5/6] Installing Chef...

"%PYTHON_EXE%" "%INSTALL_DIR%\install.py"

if errorlevel 1 (
    echo.
    echo  ERROR: Chef installation returned an error.
    pause
    exit /b 1
)

echo.
echo  [6/6] Configuring Windows...

set "CHEF_INSTALL_DIR=%INSTALL_DIR%"
set "CHEF_PYTHON_EXE=%PYTHON_EXE%"

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
"$i=$env:CHEF_INSTALL_DIR; $p=$env:CHEF_PYTHON_EXE; $w=Join-Path $i 'ChefHere.cmd'; $content='@echo off'+[Environment]::NewLine+'setlocal'+[Environment]::NewLine+'if not ""%%~1""=="""" cd /d ""%%~1""'+[Environment]::NewLine+'""'+$p+'"" ""'+(Join-Path $i 'chef.py')+'""'+[Environment]::NewLine+'exit /b %%ERRORLEVEL%%'; [IO.File]::WriteAllText($w,$content,[Text.Encoding]::Default); $keys=@(@{Path='HKCU:\Software\Classes\Directory\shell\ChefTerminal';Label='Open in Chef Terminal';Arg='%%1'},@{Path='HKCU:\Software\Classes\Directory\Background\shell\ChefTerminal';Label='Open Chef Terminal here';Arg='%%V'}); foreach($entry in $keys){New-Item -Path $entry.Path -Force | Out-Null; Set-Item -Path $entry.Path -Value $entry.Label; New-ItemProperty -Path $entry.Path -Name 'Icon' -Value ($env:SystemRoot+'\System32\cmd.exe,0') -PropertyType String -Force | Out-Null; New-Item -Path ($entry.Path+'\command') -Force | Out-Null; Set-Item -Path ($entry.Path+'\command') -Value ('""'+$w+'"" ""'+$entry.Arg+'""')}; $shell=New-Object -ComObject WScript.Shell; $desktop=[Environment]::GetFolderPath('Desktop'); $programs=[Environment]::GetFolderPath('Programs'); $folder=Join-Path $programs 'Chef Terminal'; New-Item -ItemType Directory -Path $folder -Force | Out-Null; $s=$shell.CreateShortcut((Join-Path $desktop 'Chef Terminal.lnk')); $s.TargetPath=$p; $s.Arguments='""'+(Join-Path $i 'chef.py')+'""'; $s.WorkingDirectory=$i; $s.IconLocation=$env:SystemRoot+'\System32\cmd.exe,0'; $s.Save(); $s=$shell.CreateShortcut((Join-Path $folder 'Chef Terminal.lnk')); $s.TargetPath=$p; $s.Arguments='""'+(Join-Path $i 'chef.py')+'""'; $s.WorkingDirectory=$i; $s.IconLocation=$env:SystemRoot+'\System32\cmd.exe,0'; $s.Save(); $s=$shell.CreateShortcut((Join-Path $folder 'Uninstall Chef.lnk')); $s.TargetPath=(Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'); $s.Arguments='-NoProfile -ExecutionPolicy Bypass -File ""'+(Join-Path $i 'Uninstall-Chef.ps1')+'"" -InstallDirectory ""'+$i+'""'; $s.WorkingDirectory=$i; $s.Save(); if(Test-Path (Join-Path $i 'README.md')){$s=$shell.CreateShortcut((Join-Path $folder 'Chef Documentation.lnk')); $s.TargetPath='notepad.exe'; $s.Arguments='""'+(Join-Path $i 'README.md')+'""'; $s.WorkingDirectory=$i; $s.Save()}"

if errorlevel 1 (
    echo.
    echo  WARNING: Some Windows integration steps failed.
    echo  Chef itself may still be installed.
)

echo.
echo  ==========================================
echo           INSTALLATION COMPLETE
echo  ==========================================
echo.
echo  Chef location:
echo  %INSTALL_DIR%
echo.
echo  Created:
echo   - Desktop shortcut
echo   - Start Menu shortcuts
echo   - Uninstaller shortcut
echo   - Explorer right-click integration
echo.
echo  You can now open a folder in Chef Terminal
echo  by right-clicking it in File Explorer.
echo.

choice /c YN /m "Launch Chef Terminal now"
if errorlevel 2 goto FINISH

cd /d "%INSTALL_DIR%"
"%PYTHON_EXE%" "%INSTALL_DIR%\chef.py"

:FINISH
echo.
echo  Thank you for installing Chef Terminal!
pause
exit /b 0

:CANCEL
echo.
echo  Installation cancelled.
pause
exit /b 0

REM --CHEF-ICON-BEGIN--
REM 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
REM --CHEF-ICON-END--
