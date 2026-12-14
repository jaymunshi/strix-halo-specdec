@echo off
rem Build llama-server only; pair it with the release b13171 backend DLLs from %1 (llama.cpp source) into %2 (build dir). MSVC + Ninja, one compile job (-j 1) to keep a laptop cool.
rem Usage: build_server.cmd <llama.cpp source dir> <build dir>
setlocal
if "%~2"=="" (echo usage: %~nx0 ^<src^> ^<build^> & exit /b 1)
for /f "usebackq tokens=*" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set VSDIR=%%i
if "%VSDIR%"=="" (echo no MSVC found & exit /b 2)
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 3
cmake -S "%~1" -B "%~2" -G Ninja -DCMAKE_BUILD_TYPE=Release ^
  -DGGML_BACKEND_DL=ON -DGGML_NATIVE=OFF -DGGML_VULKAN=OFF -DGGML_CPU_ALL_VARIANTS=OFF ^
  -DLLAMA_OPENSSL=OFF -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF ^
  -DLLAMA_USE_PREBUILT_UI=OFF -DLLAMA_BUILD_UI=OFF -DLLAMA_BUILD_APP=OFF || exit /b 4
cmake --build "%~2" --target llama-server -j 1 || exit /b 5
echo BUILD OK
